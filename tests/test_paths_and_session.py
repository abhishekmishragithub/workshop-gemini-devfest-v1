import shutil
from pathlib import Path

from devfest_agent.loop import apply_reference
from devfest_agent.reviewer import FixedDecisionReviewer, LocalPolicyReviewer
from devfest_agent.sandbox import run_pytest
from devfest_agent.session import RepairSession

ROOT = Path(__file__).resolve().parents[1]
STARTER = ROOT / "starter"
REFERENCE = ROOT / "solutions" / "ledgerkit"


def _copy_starter(tmp_path: Path) -> Path:
    project = tmp_path / "starter"
    shutil.copytree(STARTER, project)
    return project


def test_path_traversal_is_blocked(tmp_path: Path) -> None:
    project = _copy_starter(tmp_path)
    with RepairSession(project, LocalPolicyReviewer()) as session:
        for relative in (
            "../pyproject.toml",
            "/etc/passwd",
            "ledgerkit/../../pyproject.toml",
            ".env",
        ):
            result = session.read_file(relative)
            assert result["ok"] is False
            assert "error" in result
        listed = session.list_files("../")
        assert listed["ok"] is False


def test_symlink_escape_is_blocked(tmp_path: Path) -> None:
    project = _copy_starter(tmp_path)
    outside = tmp_path / "secret.txt"
    outside.write_text("nope", encoding="utf-8")
    link = project / "ledgerkit" / "secret.py"
    link.symlink_to(outside)
    with RepairSession(project, LocalPolicyReviewer()) as session:
        # The copy step skips symlinks, so the sandbox must not contain the link.
        assert not (session.sandbox_root / "ledgerkit" / "secret.py").exists()
        result = session.read_file("ledgerkit/secret.py")
        assert result["ok"] is False


def test_reviewer_rejection_does_not_write(tmp_path: Path) -> None:
    project = _copy_starter(tmp_path)
    original = (project / "ledgerkit" / "money.py").read_text(encoding="utf-8")
    reviewer = FixedDecisionReviewer(False, "no")
    new_content = (REFERENCE / "money.py").read_text(encoding="utf-8")
    with RepairSession(project, reviewer) as session:
        staged = session.stage_patch("ledgerkit/money.py", new_content)
        assert staged["written"] is False
        assert staged["reviewer_called"] is True
        assert reviewer.calls == 1
        assert (session.sandbox_root / "ledgerkit" / "money.py").read_text(encoding="utf-8") == original
    assert (project / "ledgerkit" / "money.py").read_text(encoding="utf-8") == original


def test_policy_blocks_before_reviewer(tmp_path: Path) -> None:
    project = _copy_starter(tmp_path)
    reviewer = FixedDecisionReviewer(True, "would approve")
    dangerous = "import os\nos.system('echo hi')\n"
    with RepairSession(project, reviewer) as session:
        staged = session.stage_patch("ledgerkit/money.py", dangerous)
        assert staged["written"] is False
        assert staged["reviewer_called"] is False
        assert reviewer.calls == 0


def test_finalize_does_not_commit_failing_tests(tmp_path: Path) -> None:
    project = _copy_starter(tmp_path)
    original = (project / "ledgerkit" / "money.py").read_text(encoding="utf-8")
    reviewer = LocalPolicyReviewer()
    comment_only = original + "\n# still broken\n"
    with RepairSession(project, reviewer) as session:
        staged = session.stage_patch("ledgerkit/money.py", comment_only)
        assert staged["written"] is True
        finalized = session.finalize()
        assert finalized["committed"] is False
    assert (project / "ledgerkit" / "money.py").read_text(encoding="utf-8") == original


def test_reference_fix_commits_only_after_approval(tmp_path: Path) -> None:
    project = _copy_starter(tmp_path)
    result = apply_reference(project, REFERENCE)
    assert result["ok"], result
    report = run_pytest(project)
    assert report.passed, report.stdout + report.stderr


def test_iteration_cap(tmp_path: Path) -> None:
    project = _copy_starter(tmp_path)
    content = (REFERENCE / "money.py").read_text(encoding="utf-8")
    with RepairSession(project, LocalPolicyReviewer(), max_iterations=1) as session:
        assert session.max_iterations == 1
        first = session.stage_patch("ledgerkit/money.py", content)
        assert first["written"] is True
        second = session.stage_patch("ledgerkit/tax.py", (REFERENCE / "tax.py").read_text(encoding="utf-8"))
        assert second["written"] is False
        assert "iteration limit" in second["error"]


def test_requested_iteration_is_clamped(tmp_path: Path) -> None:
    project = _copy_starter(tmp_path)
    with RepairSession(project, LocalPolicyReviewer(), max_iterations=100) as session:
        assert session.max_iterations == 8
