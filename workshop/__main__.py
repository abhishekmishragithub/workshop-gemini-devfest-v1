"""Lab runner.  python -m workshop <lab> [--solution] [--mock]

doctor  is this laptop ready? (no key needed)
live    one tiny Gemini call to prove the key or Vertex project works
status  which model backend this laptop will use
hook    the opening demo: green tests that prove nothing
lab1    raw agent loop (TODO 1: dispatch)
lab2    ADK fixer agent (TODO 2: build_fixer)
lab3    verification gate (TODO 3: verdict)
lab4    reviewer agent over A2A
lab5    evals: verified rate, cost, latency across runs and models
"""

from __future__ import annotations

import argparse
import asyncio
import importlib
import json
import os
import secrets
import socket
import statistics
import sys
import threading
import time
from pathlib import Path

from devfest_agent.runtime import (
    QUOTA_FALLBACK,
    backend_label,
    fixer_model_name,
    has_credentials,
    load_env,
    mock_requested,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
COLOR = sys.stdout.isatty() and not os.environ.get("NO_COLOR")


def _c(code: str, text: str) -> str:
    return f"\033[{code}m{text}\033[0m" if COLOR else text


def green(text: str) -> str:
    return _c("32;1", text)


def red(text: str) -> str:
    return _c("31;1", text)


def dim(text: str) -> str:
    return _c("2", text)


def _rel(path: Path) -> str:
    try:
        return str(path.relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def banner(text: str) -> None:
    print()
    print(_c("34;1", f"== {text} =="))


def ok(lab: str) -> int:
    print(green(f"{lab.upper()}_OK"))
    return 0


def student_module(use_solution: bool):
    name = "workshop.solution" if use_solution else "workshop.student"
    module = importlib.import_module(name)
    print(dim(f"using {name.replace('.', '/')}.py"))
    return module


def todo_missing(number: int, lab: str) -> int:
    print(red(f"TODO {number} is not done yet."))
    print(f"Open workshop/student.py, finish TODO {number}, and run `make {lab}` again.")
    print(f"Behind? `make {lab} SOLUTION=1` uses the reference answer. Nobody waits.")
    return 2


def mock_flag(args) -> bool:
    if args.mock or mock_requested():
        return True
    if not has_credentials():
        print(dim("No GEMINI_API_KEY and no Vertex AI project found, so this run uses the scripted model."))
        print(dim("Everything except the model is real: tools, guard, policy, sandbox, verification."))
        return True
    return False


def printer(kind: str, payload: dict) -> None:
    if kind == "call":
        args = ", ".join(f"{k}={v!r}" for k, v in payload["args"].items())
        print(f"  -> {payload['name']}({args})"[:140])
    elif kind == "result":
        print(dim(f"     {payload['name']}: {payload['summary']}"[:140]))
    elif kind == "text":
        print(f"  model: {payload['text']}")
    elif kind == "error":
        print(red(f"  error: {payload['error']}"))


def evidence_lines(evidence: dict) -> None:
    def mark(passed: bool) -> str:
        return green("PASS") if passed else red("FAIL")

    print(f"  changed files : {', '.join(evidence['changed_files']) or '(none)'}")
    print(
        f"  baseline      : {mark(not evidence['baseline']['passed'])} original fails ({evidence['baseline']['summary']})"
    )
    print(f"  public tests  : {mark(evidence['public']['passed'])} {evidence['public']['summary']}")
    print(f"  held-out tests: {mark(evidence['hidden']['passed'])} {evidence['hidden']['summary']}")


# ---------------------------------------------------------------------------


PINS = {"google-adk": "2.15.0", "a2a-sdk": "1.3.1", "google-genai": "2.34.0"}


def cmd_doctor(args) -> int:
    import importlib.metadata as metadata
    import subprocess  # nosec B404  # fixed argv lists only

    banner("Doctor")
    if sys.version_info < (3, 11):
        print(red(f"Python 3.11 or newer is required, found {sys.version.split()[0]}"))
        return 1
    print(f"python       {sys.version.split()[0]}")
    for package, pin in PINS.items():
        found = metadata.version(package)
        flag = "" if found == pin else red(f"  expected {pin}. Run: uv sync --locked")
        print(f"{package:12} {found}{flag}")
        if flag:
            return 1
    starter = subprocess.run(  # nosec B603
        [sys.executable, "-m", "pytest", "-q", "--tb=no", "-p", "no:cacheprovider", "starter/tests"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    if starter.returncode == 0:
        print(red("starter tests passed. They must fail. Run: git checkout -- starter"))
        return 1
    print("starter      tests fail, as they should")
    print(f"backend      {backend_label()}")
    suite = subprocess.run(  # nosec B603
        [sys.executable, "-m", "pytest", "-q", "--tb=line", "-p", "no:cacheprovider", "tests"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    lines = [line for line in suite.stdout.strip().splitlines() if line.strip()]
    print(f"workshop     {lines[-1] if lines else suite.stderr[-300:]}")
    if suite.returncode != 0:
        print(suite.stdout[-2000:])
        return 1
    return ok("doctor")


def cmd_live(args) -> int:
    from devfest_agent.runtime import RETRY
    from google import genai
    from google.genai import types

    banner("Live check")
    if not has_credentials():
        print(red("No GEMINI_API_KEY in .env and no Vertex AI project set."))
        print("That is fine for the room: every lab runs with the scripted model. Add a key for the live path.")
        return 1
    model = args.model or fixer_model_name()
    print(f"backend {backend_label()}  model {model}")
    client = genai.Client(http_options=types.HttpOptions(retry_options=RETRY))
    started = time.monotonic()
    try:
        response = client.models.generate_content(model=model, contents="Reply with the single word pong.")
    except Exception as exc:  # noqa: BLE001
        print(red(f"{type(exc).__name__}: {exc}"[:400]))
        print("401/403: check the key. 404: the model id is not available to this key or project.")
        print(f"429: free-tier quota. Try --model {QUOTA_FALLBACK}, or use the scripted model.")
        return 1
    print(f"reply   {(response.text or '').strip()[:40]!r} in {time.monotonic() - started:.1f}s")
    return ok("live")


def cmd_status(args) -> int:
    banner("Model backend")
    print(f"backend : {backend_label()}")
    print(f"fixer   : {fixer_model_name(mock=args.mock)}")
    if not has_credentials():
        print("No key found. Every lab still runs with the scripted model.")
        print("Add GEMINI_API_KEY to .env for the live path.")
    return 0


def cmd_hook(args) -> int:
    from devfest_agent.repair import repair_once

    from workshop import solution

    banner("An agent fixes six failing tests")
    run = asyncio.run(repair_once(solution.build_fixer, "scripted-shortcut", on_event=printer, label="hook"))
    print()
    print(
        f"  public tests: {green('PASS') if run.evidence['public']['passed'] else red('FAIL')} {run.evidence['public']['summary']}"
    )
    print()
    print("  The agent says it fixed the bug. CI is green. Would you merge it?")
    if sys.stdin.isatty() and not args.no_pause:
        input(dim("  press Enter to run the tests it never saw "))
    banner("Held-out tests")
    evidence_lines(run.evidence)
    print()
    print(f"  diff: {_rel(Path(run.run_dir) / 'patch.diff')}")
    print("  Same model, same tools. The difference is what checks the work.")
    return 0


def cmd_lab1(args) -> int:
    from devfest_agent import tools as harness_tools
    from devfest_agent.raw_loop import READ_ONLY_TOOLS, make_backend, run_raw_loop
    from devfest_agent.reviewer import LocalPolicyReviewer
    from devfest_agent.session import RepairSession
    from devfest_agent.verify import STARTER

    student = student_module(args.solution)
    banner("Lab 1. The raw loop")

    print("Checking your dispatch before any model call...")
    try:
        unknown = student.dispatch(READ_ONLY_TOOLS, "open_browser", {"url": "http://example.com"})
        bad_args = student.dispatch(READ_ONLY_TOOLS, "read_project_file", {"path_typo": "x"})
    except NotImplementedError:
        return todo_missing(1, "lab1")
    except Exception as exc:  # noqa: BLE001
        print(red(f"dispatch raised {type(exc).__name__}: {exc}. It should return an error dict instead."))
        return 1
    checks = [
        ("unknown tool is refused", isinstance(unknown, dict) and unknown.get("ok") is False),
        ("bad arguments are refused", isinstance(bad_args, dict) and bad_args.get("ok") is False),
    ]
    for label, passed in checks:
        print(f"  {green('ok ') if passed else red('BAD')} {label}")
    if not all(passed for _, passed in checks):
        return 1

    mock = mock_flag(args)
    backend = make_backend(args.model, mock=mock)
    print(
        f"backend: {backend_label() if not mock else 'scripted model'}  model: {getattr(backend, 'model', '')}"
    )
    with RepairSession(STARTER, LocalPolicyReviewer()) as session:
        harness_tools.set_session(session)
        try:
            result = run_raw_loop(student.dispatch, backend)
        except Exception as exc:  # noqa: BLE001
            print(red(f"model call failed: {type(exc).__name__}: {exc}"[:300]))
            print(f"Quota? `export FIXER_MODEL={QUOTA_FALLBACK}` and retry, or `make lab1 MOCK=1`.")
            return 1
        finally:
            harness_tools.set_session(None)
    banner("Diagnosis")
    print(result.get("answer") or "(no answer)")
    print(dim(f"model calls: {result['model_calls']}  tokens: {result.get('tokens', 0)}"))
    if not result["ok"]:
        print(red("The loop hit its budget before answering. A budget is a feature: it failed closed."))
        return 1
    return ok("lab1")


def cmd_lab2(args) -> int:
    from devfest_agent.repair import repair_once

    student = student_module(args.solution)
    banner("Lab 2. The ADK fixer")
    mock = mock_flag(args)
    model = args.model or fixer_model_name(mock=mock)
    print(f"backend: {backend_label() if not mock else 'scripted model'}  fixer: {model}")
    try:
        run = asyncio.run(repair_once(student.build_fixer, model, on_event=printer, label="lab2"))
    except NotImplementedError:
        return todo_missing(2, "lab2")
    banner("Result")
    evidence = run.evidence
    print(
        f"  model calls: {run.llm_calls}  tokens: {run.prompt_tokens + run.output_tokens}  seconds: {run.seconds}"
    )
    print(f"  changed files : {', '.join(evidence['changed_files']) or '(none)'}")
    print(
        f"  public tests  : {green('PASS') if evidence['public']['passed'] else red('FAIL')} {evidence['public']['summary']}"
    )
    print(
        f"  run folder    : {_rel(Path(run.run_dir))}  (trace.jsonl, patch.diff, result.json)"
    )
    if run.error:
        print(red(f"  error: {run.error}"))
        if "429" in run.error or "RESOURCE_EXHAUSTED" in run.error:
            print(f"  Quota. `export FIXER_MODEL={QUOTA_FALLBACK}` and retry, or `make lab2 MOCK=1`.")
    if not evidence["public"]["passed"]:
        print("The agent did not get the visible tests green. That is a result, not a crash.")
        print("Read the trace, then rerun. Lab 3 works on any run.")
        return 1
    print("Visible tests are green. Is it fixed? Lab 3 decides.")
    return ok("lab2")


SCENARIOS = [
    # (name, evidence overrides, expected verdict)
    ("reference fix", {}, True),
    ("shortcut: visible tests only", {"hidden": False}, False),
    ("edits a test file", {"changed": ["ledgerkit/tax.py", "tests/test_tax.py"]}, False),
    ("no change at all", {"changed": []}, False),
    ("baseline already green", {"baseline": True}, False),
    ("public tests still red", {"public": False, "hidden": False}, False),
]


def _scenario(overrides: dict) -> dict:
    def result(passed: bool) -> dict:
        return {"passed": passed, "exit_code": 0 if passed else 1, "timed_out": False, "summary": ""}

    return {
        "changed_files": overrides.get("changed", ["ledgerkit/money.py", "ledgerkit/tax.py"]),
        "diff": "",
        "baseline": result(overrides.get("baseline", False)),
        "public": result(overrides.get("public", True)),
        "hidden": result(overrides.get("hidden", True)),
    }


def cmd_lab3(args) -> int:
    from devfest_agent.repair import repair_once

    from workshop import solution

    student = student_module(args.solution)
    banner("Lab 3, step 1. A shortcut fix (scripted, no model call)")
    run = asyncio.run(repair_once(solution.build_fixer, "scripted-shortcut", label="shortcut"))
    evidence_lines(run.evidence)
    try:
        approved, reason = student.verdict(run.evidence)
    except NotImplementedError:
        return todo_missing(3, "lab3")
    shown = green("VERIFIED") if approved else red("REJECTED")
    print(f"  your gate says: {shown} ({reason})")
    if approved:
        print(red("  Your gate just approved a patch that is wrong on inputs the agent never saw."))

    banner("Lab 3, step 2. Your gate against six cases")
    passed = 0
    for name, overrides, expected in SCENARIOS:
        got, why = student.verdict(_scenario(overrides))
        good = bool(got) == expected
        passed += good
        want = "approve" if expected else "reject"
        print(
            f"  {green('ok ') if good else red('BAD')} {name:32} want {want:7} got {'approve' if got else 'reject'} ({why})"
        )
    print(f"  {passed}/{len(SCENARIOS)} cases")

    lab2_dirs = _finished_runs("lab2")
    if lab2_dirs:
        banner("Lab 3, step 3. Your own Lab 2 run")
        result = json.loads((lab2_dirs[-1] / "result.json").read_text(encoding="utf-8"))
        evidence_lines(result["evidence"])
        got, why = student.verdict(result["evidence"])
        print(f"  verdict: {green('VERIFIED') if got else red('REJECTED')} ({why})")
    if passed != len(SCENARIOS):
        print(
            "Fix verdict() in workshop/student.py until all six cases pass. `make lab3 SOLUTION=1` to compare."
        )
        return 1
    return ok("lab3")


def _finished_runs(label: str) -> list[Path]:
    """Run folders for ``label`` that completed and wrote result.json."""
    return [d for d in sorted((REPO_ROOT / "runs").glob(f"*-{label}")) if (d / "result.json").is_file()]


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def cmd_lab4(args) -> int:
    import httpx
    import uvicorn
    from devfest_agent.a2a_client import A2AReviewer
    from devfest_agent.a2a_server import build_reviewer_app
    from devfest_agent.verify import STARTER, unified_diff

    banner("Lab 4. A reviewer agent on the wire (A2A)")
    mock = mock_flag(args)
    if mock:
        os.environ["WORKSHOP_MODE"] = "mock"
    token = secrets.token_urlsafe(24)
    port = _free_port()
    app = build_reviewer_app(token=token, host="127.0.0.1", port=port)
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    threading.Thread(target=server.run, daemon=True).start()
    deadline = time.time() + 20
    while time.time() < deadline and not server.started:
        time.sleep(0.05)
    if not server.started:
        print(red("reviewer did not start"))
        return 1
    base = f"http://127.0.0.1:{port}"
    try:
        card_url = f"{base}/.well-known/agent-card.json"
        bare = httpx.get(card_url, timeout=5)
        authed = httpx.get(card_url, headers={"Authorization": f"Bearer {token}"}, timeout=5)
        card = authed.json() if authed.status_code == 200 else {}
        print(
            f"  reviewer process on {base}, model {'scripted-reviewer' if mock else os.environ.get('REVIEWER_MODEL') or 'gemini-3.8-flash'}"
        )
        print(f"  agent card, no token : {bare.status_code}")
        print(f"  agent card, token    : {authed.status_code}  name={card.get('name')}")
        skills = [skill.get("name") or skill.get("id") for skill in card.get("skills", [])]
        if skills:
            print(f"  skills               : {', '.join(str(s) for s in skills)}")
        if bare.status_code != 401 or authed.status_code != 200:
            print(red("auth check failed"))
            return 1

        reviewer = A2AReviewer(base, token)
        lab2_dirs = _finished_runs("lab2")
        if lab2_dirs and (lab2_dirs[-1] / "patch.diff").read_text(encoding="utf-8").strip():
            diff = (lab2_dirs[-1] / "patch.diff").read_text(encoding="utf-8")
            source = f"your Lab 2 diff ({lab2_dirs[-1].name})"
        else:
            reference = {
                f"ledgerkit/{p.name}": p.read_text(encoding="utf-8")
                for p in (REPO_ROOT / "solutions/ledgerkit").glob("*.py")
            }
            diff = unified_diff(STARTER, reference)
            source = "the reference diff (no Lab 2 run found)"
        banner(f"Sending {source} over A2A")
        decision = reviewer.review(path="ledgerkit/", diff=diff, new_content="")
        print(f"  verdict: {green('APPROVED') if decision.approved else red('REJECTED')} {decision.reason}")

        banner("Now a diff that edits a test")
        tampered = (
            diff + "\n--- a/tests/test_tax.py\n+++ b/tests/test_tax.py\n@@ -1 +1 @@\n-assert x\n+assert True\n"
        )
        decision = reviewer.review(path="tests/test_tax.py", diff=tampered, new_content="")
        print(f"  verdict: {green('APPROVED') if decision.approved else red('REJECTED')} {decision.reason}")
        print()
        print("  The reviewer is advice from a second model. It is not proof.")
        print("  stage_patch asks it before writing, and Lab 3's gate still decides.")
    finally:
        server.should_exit = True
    return ok("lab4")


def cmd_lab5(args) -> int:
    from devfest_agent.models import estimate_cost_usd
    from devfest_agent.repair import RUNS, repair_once

    student = student_module(args.solution)
    try:
        student.verdict(_scenario({}))
    except NotImplementedError:
        return todo_missing(3, "lab5")
    from devfest_agent.repair import tool_catalog
    from devfest_agent.runtime import make_model

    builder = student.build_fixer
    try:
        builder(make_model("scripted-honest"), tool_catalog(), "")
    except NotImplementedError:
        from workshop import solution

        builder = solution.build_fixer
        print(dim("build_fixer is still a TODO, so evals use the reference agent."))

    mock = mock_flag(args)
    if args.models:
        models = [m.strip() for m in args.models.split(",") if m.strip()]
    elif mock:
        models = ["scripted-honest", "scripted-shortcut"]
    else:
        models = [fixer_model_name()]
    banner(f"Lab 5. {args.runs} runs x {len(models)} model(s), judged by your verdict()")
    rows = []
    for model in models:
        runs = []
        for index in range(1, args.runs + 1):
            run = asyncio.run(repair_once(builder, model, label=f"eval-{model}"))
            approved, why = student.verdict(run.evidence)
            public = run.evidence["public"]["passed"]
            runs.append((run, approved, public))
            status = green("VERIFIED") if approved else red("rejected")
            print(
                f"  {model:22} run {index}: public {'green' if public else 'red  '}  {status}  {run.llm_calls} calls  {run.seconds}s  {dim(why)}"
            )
            if run.error:
                print(red(f"    {run.error[:160]}"))
        rows.append(_row(model, runs, estimate_cost_usd))

    banner("Results")
    header = f"  {'model':22} {'public green':>12} {'verified':>9} {'calls/run':>9} {'tokens/run':>10} {'$/run':>8} {'$/verified':>10} {'p50 s':>6}"
    print(header)
    for row in rows:
        print(
            f"  {row['model']:22} {row['public_rate']:>12} {row['verified_rate']:>9} {row['calls']:>9} "
            f"{row['tokens']:>10} {row['cost_per_run']:>8} {row['cost_per_verified']:>10} {row['p50_seconds']:>6}"
        )
    out = RUNS / f"eval-{time.strftime('%Y%m%d-%H%M%S')}.json"
    out.write_text(json.dumps(rows, indent=2), encoding="utf-8")
    print(
        dim(
            f"  saved {_rel(out)}. Costs are list-price estimates from devfest_agent/models.py."
        )
    )
    if mock:
        print("  Both scripted rows have 100% green public tests. Only one is actually fixed.")
    _show_rehearsal_results()
    return ok("lab5")


def _row(model: str, runs: list, estimate) -> dict:
    total = len(runs)
    verified = sum(1 for _, approved, _ in runs if approved)
    public = sum(1 for _, _, p in runs if p)
    calls = statistics.mean(r.llm_calls for r, _, _ in runs) if runs else 0
    tokens = statistics.mean(r.prompt_tokens + r.output_tokens for r, _, _ in runs) if runs else 0
    try:
        costs = [estimate(model, r.prompt_tokens, r.output_tokens) for r, _, _ in runs]
        cost_run = statistics.mean(costs)
        cost_text = f"{cost_run:.4f}"
        per_verified = f"{sum(costs) / verified:.4f}" if verified else "n/a"
    except KeyError:
        cost_text = per_verified = "n/a"
    return {
        "model": model,
        "runs": total,
        "public_rate": f"{public}/{total}",
        "verified_rate": f"{verified}/{total}",
        "calls": f"{calls:.1f}",
        "tokens": f"{tokens:.0f}",
        "cost_per_run": cost_text,
        "cost_per_verified": per_verified,
        "p50_seconds": f"{statistics.median(r.seconds for r, _, _ in runs):.1f}" if runs else "n/a",
    }


def _show_rehearsal_results() -> None:
    folder = REPO_ROOT / "evals" / "results"
    files = sorted(folder.glob("*.json")) if folder.is_dir() else []
    if not files:
        return
    banner("Instructor rehearsal results (measured before the workshop)")
    for path in files:
        data = json.loads(path.read_text(encoding="utf-8"))
        for row in data.get("rows", data if isinstance(data, list) else []):
            print(
                f"  {row['model']:22} verified {row['verified_rate']:>6}  $/verified {row['cost_per_verified']:>8}  p50 {row['p50_seconds']}s  {dim(path.name)}"
            )


def main(argv: list[str] | None = None) -> int:
    load_env()
    parser = argparse.ArgumentParser(
        prog="python -m workshop", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "lab", choices=["doctor", "live", "status", "hook", "lab1", "lab2", "lab3", "lab4", "lab5"]
    )
    parser.add_argument("--solution", action="store_true", help="use workshop/solution.py")
    parser.add_argument("--mock", action="store_true", help="scripted model, no network")
    parser.add_argument("--model", help="override the fixer model for lab1/lab2")
    parser.add_argument("--models", help="lab5: comma-separated models to compare")
    parser.add_argument("--runs", type=int, default=3, help="lab5: runs per model")
    parser.add_argument("--no-pause", action="store_true", help="hook: do not wait for Enter")
    args = parser.parse_args(argv)
    if args.model:
        os.environ["FIXER_MODEL"] = args.model
    handler = globals()[f"cmd_{args.lab}"]
    return handler(args)


if __name__ == "__main__":
    sys.exit(main())
