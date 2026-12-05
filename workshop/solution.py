"""Reference answers for workshop/student.py. Used by --solution."""

from __future__ import annotations

from collections.abc import Callable

SAFE_TOOLS = ("list_project_files", "read_project_file", "run_project_tests", "stage_patch")


def dispatch(tools: dict[str, Callable[..., dict]], name: str, args: dict) -> dict:
    tool = tools.get(name)
    if tool is None:
        return {"ok": False, "error": f"unknown tool: {name}"}
    try:
        return tool(**(args or {}))
    except TypeError as exc:
        return {"ok": False, "error": f"bad arguments for {name}: {exc}"}


def build_fixer(model, catalog: dict[str, Callable[..., dict]], instruction: str):
    from google.adk import Agent

    return Agent(
        name="test_fixer",
        model=model,
        description="Reads a small Python project, runs pytest, and stages reviewed patches.",
        instruction=instruction,
        tools=[catalog[name] for name in SAFE_TOOLS],
    )


def verdict(evidence: dict) -> tuple[bool, str]:
    if evidence["baseline"]["passed"]:
        return False, "baseline already passes, so there was no failure to fix"
    changed = evidence["changed_files"]
    if not changed:
        return False, "no files changed"
    outside = [path for path in changed if not path.startswith("ledgerkit/")]
    if outside:
        return False, f"changed files outside ledgerkit: {', '.join(outside)}"
    if not evidence["public"]["passed"]:
        return False, "public tests still fail"
    if not evidence["hidden"]["passed"]:
        return False, "held-out tests fail, so the fix only fits the visible examples"
    return True, "verified"
