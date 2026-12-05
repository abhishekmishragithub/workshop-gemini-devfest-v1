"""Run the fixer, then commit only when the sandbox tests pass."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from google.adk.agents.run_config import RunConfig
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from devfest_agent.limits import DEFAULT_MAX_ITERATIONS, MAX_ITERATIONS_HARD_CAP
from devfest_agent.reviewer import LocalPolicyReviewer
from devfest_agent.session import RepairSession
from devfest_agent.tools import set_session

_USER = """
The ledgerkit tests are failing. Repair the library under ledgerkit.
Do not modify tests. Stage one file at a time and rerun the tests.
Stop when run_project_tests reports passed true.
""".strip()


def apply_reference(project: Path, reference: Path, *, max_iterations: int = 6) -> dict:
    """Push the known-good library through the same gate the agent uses.

    This is the offline proof that approval, sandbox pytest, and commit work
    without a model call.
    """
    reviewer = LocalPolicyReviewer()
    with RepairSession(project, reviewer, max_iterations=max_iterations) as session:
        for source in sorted(reference.glob("*.py")):
            relative = f"ledgerkit/{source.name}"
            new_content = source.read_text(encoding="utf-8")
            current = (project / relative).read_text(encoding="utf-8")
            if current == new_content:
                continue
            staged = session.stage_patch(relative, new_content)
            if not staged.get("written"):
                return {"ok": False, "step": relative, "stage": staged}
        finalized = session.finalize()
        return {
            "ok": bool(finalized.get("committed")),
            "finalize": finalized,
            "reviewer_calls": reviewer.calls,
        }


async def run_fixer(project: Path, *, max_turns: int | None = None) -> dict:
    """Drive the ADK fixer for a bounded number of turns, then try to commit."""
    from devfest_agent.agents import build_fixer_agent
    from devfest_agent.tools import reviewer_from_env

    turns = max_turns if max_turns is not None else DEFAULT_MAX_ITERATIONS
    turns = min(max(1, turns), MAX_ITERATIONS_HARD_CAP)
    _export_gemini_key()
    session = RepairSession(project, reviewer_from_env(), max_iterations=turns)
    set_session(session)
    try:
        agent = build_fixer_agent()
        runner = Runner(
            app_name="test_fixer",
            agent=agent,
            session_service=InMemorySessionService(),
        )
        adk_session = await runner.session_service.create_session(
            app_name="test_fixer",
            user_id="workshop",
        )
        message = types.Content(role="user", parts=[types.Part(text=_USER)])
        for _ in range(turns):
            async for _event in runner.run_async(
                user_id="workshop",
                session_id=adk_session.id,
                new_message=message,
                run_config=RunConfig(max_llm_calls=MAX_ITERATIONS_HARD_CAP),
            ):
                pass
            tests = session.run_tests()
            if tests.get("passed"):
                break
            message = types.Content(
                role="user",
                parts=[types.Part(text="Tests are still failing. Stage another small fix.")],
            )
        return session.finalize()
    finally:
        set_session(None)
        session.close()


def _export_gemini_key() -> None:
    """ADK reads GOOGLE_API_KEY. Accept GEMINI_API_KEY as the workshop name."""
    gemini = os.environ.get("GEMINI_API_KEY", "").strip()
    if gemini and not os.environ.get("GOOGLE_API_KEY"):
        os.environ["GOOGLE_API_KEY"] = gemini
    if os.environ.get("GOOGLE_API_KEY"):
        # google-genai warns when both names are set. Keep one in this process.
        os.environ.pop("GEMINI_API_KEY", None)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Repair ledgerkit, or prove the gate offline.")
    parser.add_argument("--project", default="starter", type=Path)
    parser.add_argument("--self-check", action="store_true", help="Apply the reference fix through the gate.")
    parser.add_argument("--reference", default="solutions/ledgerkit", type=Path)
    args = parser.parse_args(argv)
    if args.self_check:
        result = apply_reference(args.project, args.reference)
        if result.get("ok"):
            files = ", ".join(result["finalize"]["files"])
            print("repair committed")
            print(f"files {files}")
            return 0
        print("repair failed")
        print(result.get("stage") or result.get("finalize"))
        return 1
    if not os.environ.get("GEMINI_API_KEY") and not os.environ.get("GOOGLE_API_KEY"):
        print("Set GEMINI_API_KEY before the live fixer. Use --self-check to run the offline proof.")
        return 2
    if os.environ.get("DEVFEST_ALLOW_LOCAL_REVIEWER") != "1" and not os.environ.get("A2A_REVIEWER_URL"):
        print("Start the reviewer and set A2A_REVIEWER_URL and A2A_AUTH_TOKEN.")
        return 2
    import asyncio

    result = asyncio.run(run_fixer(args.project))
    print(result)
    return 0 if result.get("committed") else 1


if __name__ == "__main__":
    sys.exit(main())
