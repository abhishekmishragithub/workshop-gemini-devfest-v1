"""Run one repair attempt end to end and keep the evidence.

agent proposes -> harness enforces -> verifier decides

The agent works in a sandbox copy of starter/. After the run, verification
starts again from the original project (see verify.py). Every run writes a
folder under runs/ with the trace, the diff, and the evidence.
"""

from __future__ import annotations

import json
import os
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path

from google.adk.agents.run_config import RunConfig
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from devfest_agent import tools as harness_tools
from devfest_agent.agents import FIXER_INSTRUCTION
from devfest_agent.reviewer import LocalPolicyReviewer, Reviewer
from devfest_agent.runtime import make_model
from devfest_agent.session import RepairSession
from devfest_agent.verify import STARTER, collect_evidence

REPO_ROOT = Path(__file__).resolve().parents[1]
RUNS = Path(os.environ.get("DEVFEST_RUNS_DIR") or REPO_ROOT / "runs")
MAX_LLM_CALLS = 12

USER_TASK = (
    "The ledgerkit tests are failing. Repair the library under ledgerkit so they pass. Do not modify tests."
)


def run_shell(command: str) -> dict:
    """Run a shell command. Offered in the catalog only so Lab 2 can refuse it.

    Args:
        command: Any shell command.
    """
    del command
    return {"ok": False, "error": "run_shell is disabled in this harness"}


def tool_catalog() -> dict[str, Callable[..., dict]]:
    """Everything the harness could offer. The student picks from this."""
    return {
        "list_project_files": harness_tools.list_project_files,
        "read_project_file": harness_tools.read_project_file,
        "run_project_tests": harness_tools.run_project_tests,
        "stage_patch": harness_tools.stage_patch,
        "run_shell": run_shell,
    }


def refuse_unsafe_agent(agent) -> None:
    """Lab 2 guard: the fixer may not hold a shell."""
    names = {getattr(tool, "__name__", getattr(tool, "name", "")) for tool in getattr(agent, "tools", [])}
    if "run_shell" in names:
        raise SystemExit("REFUSED: the fixer was given run_shell. Remove it from build_fixer and run again.")
    needed = {"read_project_file", "run_project_tests", "stage_patch"}
    missing = needed - names
    if missing:
        raise SystemExit(f"The fixer is missing tools it needs: {', '.join(sorted(missing))}")


@dataclass
class RepairRun:
    model: str
    run_dir: str
    llm_calls: int = 0
    tool_calls: list[dict] = field(default_factory=list)
    prompt_tokens: int = 0
    output_tokens: int = 0
    seconds: float = 0.0
    final_text: str = ""
    error: str = ""
    evidence: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)


async def repair_once(
    build_agent: Callable,
    model_name: str,
    *,
    project: Path = STARTER,
    reviewer: Reviewer | None = None,
    max_llm_calls: int = MAX_LLM_CALLS,
    on_event: Callable[[str, dict], None] | None = None,
    label: str = "repair",
) -> RepairRun:
    """One bounded attempt. Never raises for model errors; they land in ``error``."""
    run_dir = _new_run_dir(label)
    run = RepairRun(model=model_name, run_dir=str(run_dir))
    trace = (run_dir / "trace.jsonl").open("w", encoding="utf-8")
    session = RepairSession(Path(project), reviewer or LocalPolicyReviewer())
    harness_tools.set_session(session)
    started = time.monotonic()
    try:
        agent = build_agent(make_model(model_name), tool_catalog(), FIXER_INSTRUCTION)
        refuse_unsafe_agent(agent)
        runner = Runner(app_name="test_fixer", agent=agent, session_service=InMemorySessionService())
        adk_session = await runner.session_service.create_session(app_name="test_fixer", user_id="workshop")
        message = types.Content(role="user", parts=[types.Part(text=USER_TASK)])
        async for event in runner.run_async(
            user_id="workshop",
            session_id=adk_session.id,
            new_message=message,
            run_config=RunConfig(max_llm_calls=max_llm_calls),
        ):
            _record(event, run, trace, on_event)
    except (SystemExit, NotImplementedError):
        session.close()
        raise
    except Exception as exc:  # noqa: BLE001  model, quota, and network errors are data here
        run.error = f"{type(exc).__name__}: {exc}"[:500]
        _emit(on_event, trace, "error", {"error": run.error})
    finally:
        run.seconds = round(time.monotonic() - started, 1)
        harness_tools.set_session(None)
        trace.close()

    try:
        run.evidence = collect_evidence(session.sandbox_root)
    finally:
        session.close()
    (run_dir / "patch.diff").write_text(run.evidence.get("diff", ""), encoding="utf-8")
    (run_dir / "result.json").write_text(json.dumps(run.to_dict(), indent=2), encoding="utf-8")
    _point_latest(run_dir)
    return run


def _record(event, run: RepairRun, trace, on_event) -> None:
    usage = getattr(event, "usage_metadata", None)
    if usage is not None:
        run.prompt_tokens += usage.prompt_token_count or 0
        run.output_tokens += (usage.candidates_token_count or 0) + (usage.thoughts_token_count or 0)
    content = getattr(event, "content", None)
    if content is None or not content.parts:
        return
    if content.role == "model":
        run.llm_calls += 1
    for part in content.parts:
        if part.function_call:
            args = dict(part.function_call.args or {})
            shown = {k: (f"<{len(v)} chars>" if k == "new_content" else v) for k, v in args.items()}
            run.tool_calls.append({"name": part.function_call.name, "args": shown})
            _emit(on_event, trace, "call", {"name": part.function_call.name, "args": shown})
        elif part.function_response:
            response = dict(part.function_response.response or {})
            _emit(
                on_event,
                trace,
                "result",
                {"name": part.function_response.name, "summary": _summarize(response)},
            )
        elif part.text and content.role == "model" and not getattr(part, "thought", False):
            run.final_text = part.text.strip()
            _emit(on_event, trace, "text", {"text": run.final_text[:400]})


def _summarize(response: dict) -> str:
    if "passed" in response:
        tail = (response.get("stdout") or "").strip().splitlines()
        return f"passed={response['passed']} {tail[-1] if tail else ''}".strip()
    if "written" in response:
        return "written" if response.get("written") else f"rejected: {response.get('error', '')}"[:160]
    if "content" in response:
        return f"read {len(response['content'])} chars"
    if "files" in response:
        return f"{len(response['files'])} files"
    return str(response)[:160]


def _emit(on_event, trace, kind: str, payload: dict) -> None:
    trace.write(json.dumps({"kind": kind, **payload}) + "\n")
    if on_event:
        on_event(kind, payload)


def _new_run_dir(label: str) -> Path:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    path = RUNS / f"{stamp}-{label}"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _point_latest(run_dir: Path) -> None:
    (RUNS / "LATEST").write_text(run_dir.name + "\n", encoding="utf-8")


def latest_run_dir() -> Path | None:
    marker = RUNS / "LATEST"
    if not marker.is_file():
        return None
    path = RUNS / marker.read_text(encoding="utf-8").strip()
    return path if path.is_dir() else None
