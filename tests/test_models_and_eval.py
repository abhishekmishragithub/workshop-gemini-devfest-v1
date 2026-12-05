import json
from pathlib import Path

import pytest
from devfest_agent.models import estimate_cost_usd, resolve_model
from devfest_agent.trajectory import average_score, exact_tool_score
from google.adk.evaluation.eval_config import EvalConfig
from google.adk.evaluation.eval_set import EvalSet

ROOT = Path(__file__).resolve().parents[1]


def test_model_fallback_and_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("FIXER_MODEL", raising=False)
    monkeypatch.delenv("REVIEWER_MODEL", raising=False)
    monkeypatch.delenv("WORKSHOP_TIER", raising=False)
    monkeypatch.delenv("WORKSHOP_MODE", raising=False)
    assert resolve_model("fixer") == "gemini-4-hydrogen"
    assert resolve_model("reviewer") == "gemini-3.8-flash"
    monkeypatch.setenv("WORKSHOP_TIER", "paid")
    assert resolve_model("reviewer") == "gemini-4-argon"
    monkeypatch.setenv("FIXER_MODEL", "gemini-3.5-flash-lite")
    assert resolve_model("fixer") == "gemini-3.5-flash-lite"
    monkeypatch.setenv("REVIEWER_MODEL", "bad model")
    with pytest.raises(ValueError):
        resolve_model("reviewer")


def test_price_table_matches_checked_rates() -> None:
    hydrogen = estimate_cost_usd("gemini-4-hydrogen", 1_000_000, 1_000_000)
    argon = estimate_cost_usd("gemini-4-argon", 1_000_000, 1_000_000)
    lite = estimate_cost_usd("gemini-3.5-flash-lite", 1_000_000, 1_000_000)
    assert hydrogen == pytest.approx(9.00)
    assert argon == pytest.approx(24.00)
    assert lite == pytest.approx(2.80)


def test_eval_files_match_adk_schema() -> None:
    eval_set = EvalSet.model_validate_json((ROOT / "evals" / "fixer.evalset.json").read_text())
    config = EvalConfig.model_validate_json((ROOT / "evals" / "test_config.json").read_text())
    assert eval_set.eval_set_id == "fixer_tool_args"
    assert len(eval_set.eval_cases) == 3
    assert config.multi_run_config is not None
    assert config.multi_run_config.num_runs == 5
    assert "tool_trajectory_avg_score" in config.criteria


def test_exact_tool_arguments() -> None:
    expected = json.loads((ROOT / "evals" / "fixer.evalset.json").read_text())
    scores = []
    for case in expected["eval_cases"]:
        uses = case["conversation"][0]["intermediate_data"]["tool_uses"]
        scores.append(exact_tool_score(uses, uses))
        wrong = [{"name": uses[0]["name"], "args": {"nope": True}}]
        assert exact_tool_score(wrong, uses) == 0.0
    assert average_score(scores) == 1.0
