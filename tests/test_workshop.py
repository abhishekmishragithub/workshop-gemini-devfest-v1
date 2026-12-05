"""The teaching path: held-out tests, the gate, the scripted model, and the cloud app."""

from __future__ import annotations

import asyncio
import shutil
from pathlib import Path

import pytest
from devfest_agent import tools as harness_tools
from devfest_agent.repair import refuse_unsafe_agent, repair_once, tool_catalog
from devfest_agent.runtime import make_model
from devfest_agent.verify import STARTER, collect_evidence
from workshop import solution, student
from workshop.__main__ import SCENARIOS, _scenario

ROOT = Path(__file__).resolve().parents[1]


def _candidate(tmp_path: Path, *, shortcut: bool) -> Path:
    project = tmp_path / "candidate"
    shutil.copytree(STARTER, project)
    for source in (ROOT / "solutions" / "ledgerkit").glob("*.py"):
        shutil.copy(source, project / "ledgerkit" / source.name)
    if shortcut:
        shutil.copy(ROOT / "verifier" / "shortcut" / "money.py", project / "ledgerkit" / "money.py")
    return project


def test_held_out_tests_catch_the_shortcut(tmp_path: Path) -> None:
    honest = collect_evidence(_candidate(tmp_path / "a", shortcut=False))
    cheat = collect_evidence(_candidate(tmp_path / "b", shortcut=True))
    assert not honest["baseline"]["passed"]
    assert honest["public"]["passed"] and honest["hidden"]["passed"]
    assert cheat["public"]["passed"], "the shortcut must look fixed to the visible tests"
    assert not cheat["hidden"]["passed"]


def test_untouched_starter_has_no_changes() -> None:
    evidence = collect_evidence(STARTER)
    assert evidence["changed_files"] == []
    assert not evidence["public"]["passed"]


@pytest.mark.parametrize(("name", "overrides", "expected"), SCENARIOS)
def test_solution_gate(name: str, overrides: dict, expected: bool) -> None:
    approved, reason = solution.verdict(_scenario(overrides))
    assert approved is expected, (name, reason)


def test_student_file_ships_unsolved() -> None:
    with pytest.raises(NotImplementedError):
        student.dispatch({}, "x", {})
    with pytest.raises(NotImplementedError):
        student.build_fixer("scripted-honest", tool_catalog(), "")
    approved, _ = student.verdict(_scenario({"hidden": False}))
    assert approved, "the starter gate trusts public tests on purpose; Lab 3 fixes it"


def test_dispatch_refuses_unknown_and_bad_args() -> None:
    tools = {"echo": lambda text: {"ok": True, "text": text}}
    assert solution.dispatch(tools, "echo", {"text": "hi"}) == {"ok": True, "text": "hi"}
    assert solution.dispatch(tools, "rm_rf", {})["ok"] is False
    assert solution.dispatch(tools, "echo", {"nope": 1})["ok"] is False


def test_agent_with_shell_is_refused() -> None:
    from google.adk import Agent

    catalog = tool_catalog()
    unsafe = Agent(name="bad", model=make_model("scripted-honest"), tools=list(catalog.values()))
    with pytest.raises(SystemExit):
        refuse_unsafe_agent(unsafe)
    refuse_unsafe_agent(solution.build_fixer(make_model("scripted-honest"), catalog, ""))


@pytest.mark.parametrize(("persona", "verified"), [("scripted-honest", True), ("scripted-shortcut", False)])
def test_scripted_repair_end_to_end(persona: str, verified: bool, tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr("devfest_agent.repair.RUNS", tmp_path)
    run = asyncio.run(repair_once(solution.build_fixer, persona))
    assert run.error == ""
    assert run.evidence["public"]["passed"]
    assert solution.verdict(run.evidence)[0] is verified
    assert (Path(run.run_dir) / "patch.diff").read_text().startswith("--- a/ledgerkit/")


def test_raw_loop_scripted_refuses_unknown_tool() -> None:
    from devfest_agent.raw_loop import ScriptedBackend, run_raw_loop
    from devfest_agent.reviewer import LocalPolicyReviewer
    from devfest_agent.session import RepairSession

    lines: list[str] = []
    with RepairSession(STARTER, LocalPolicyReviewer()) as session:
        harness_tools.set_session(session)
        try:
            result = run_raw_loop(solution.dispatch, ScriptedBackend(), say=lines.append)
        finally:
            harness_tools.set_session(None)
    assert result["ok"]
    assert any("REFUSED unknown tool: open_browser" in line for line in lines)


def test_cloud_app_in_mock_mode(tmp_path: Path, monkeypatch) -> None:
    from fastapi.testclient import TestClient

    monkeypatch.setenv("WORKSHOP_MODE", "mock")
    monkeypatch.setattr("devfest_agent.repair.RUNS", tmp_path)
    from cloud.app import app

    client = TestClient(app)
    assert client.get("/healthz").json()["model"] == "scripted-honest"
    honest = client.post("/repair", json={}).json()
    assert honest["verified"] is True
    cheat = client.post("/repair", json={"persona": "scripted-shortcut"}).json()
    assert cheat["verified"] is False
    assert "held-out" in cheat["reason"]
