"""Independent verification. The model never runs this and never sees its inputs.

The fixer works in a sandbox copy and can see ``tests/``. Verification starts
from the original project again, applies only the files the fixer changed, and
collects three pieces of evidence:

* baseline: the original project fails its public tests (the bug is real)
* public: the candidate passes the public tests
* hidden: the candidate passes held-out tests the fixer was never shown

Deciding what that evidence means is the job of ``verdict`` (Lab 3).
"""

from __future__ import annotations

import difflib
import shutil
import tempfile
from pathlib import Path

from devfest_agent.sandbox import SandboxResult, copy_project, run_pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
STARTER = REPO_ROOT / "starter"
HIDDEN_TESTS = REPO_ROOT / "verifier" / "hidden_tests"

_TRACKED_SUFFIXES = {".py", ".ini", ".toml", ".cfg", ".txt", ".md"}


def snapshot(root: Path) -> dict[str, str]:
    """Return {relative path: text} for the project files we compare."""
    root = Path(root).resolve()
    files: dict[str, str] = {}
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.is_symlink() or path.suffix not in _TRACKED_SUFFIXES:
            continue
        relative = path.relative_to(root)
        if any(part.startswith(".") or part == "__pycache__" for part in relative.parts):
            continue
        files[relative.as_posix()] = path.read_text(encoding="utf-8")
    return files


def changed_files(original: Path, candidate: Path) -> dict[str, str]:
    """Files whose text differs between the original project and the candidate."""
    before = snapshot(original)
    after = snapshot(candidate)
    changed = {path: text for path, text in after.items() if before.get(path) != text}
    for path in before:
        if path not in after:
            changed[path] = ""
    return changed


def unified_diff(original: Path, changes: dict[str, str]) -> str:
    """A reviewable diff of ``changes`` against ``original``."""
    chunks: list[str] = []
    for relative, new_text in sorted(changes.items()):
        old_path = Path(original) / relative
        old_text = old_path.read_text(encoding="utf-8") if old_path.is_file() else ""
        chunks.extend(
            difflib.unified_diff(
                old_text.splitlines(keepends=True),
                new_text.splitlines(keepends=True),
                fromfile=f"a/{relative}",
                tofile=f"b/{relative}",
            )
        )
    return "".join(chunks)


def collect_evidence(candidate: Path, *, original: Path = STARTER, hidden_tests: Path = HIDDEN_TESTS) -> dict:
    """Run baseline, public, and held-out tests. Returns plain data, no decision."""
    original = Path(original).resolve()
    changes = changed_files(original, candidate)
    with tempfile.TemporaryDirectory(prefix="devfest-verify-") as tmp:
        work = Path(tmp)

        baseline_dir = work / "baseline" / "project"
        copy_project(original, baseline_dir)
        baseline = run_pytest(baseline_dir)

        public_dir = work / "public" / "project"
        copy_project(original, public_dir)
        _apply(public_dir, changes)
        public = run_pytest(public_dir)

        hidden_dir = work / "hidden" / "project"
        copy_project(original, hidden_dir)
        _apply(hidden_dir, changes)
        shutil.rmtree(hidden_dir / "tests")
        shutil.copytree(hidden_tests, hidden_dir / "tests")
        hidden = run_pytest(hidden_dir)

    return {
        "changed_files": sorted(changes),
        "diff": unified_diff(original, changes),
        "baseline": _summary(baseline),
        "public": _summary(public),
        "hidden": _summary(hidden),
    }


def _apply(project: Path, changes: dict[str, str]) -> None:
    for relative, text in changes.items():
        target = project / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")


def _summary(result: SandboxResult) -> dict:
    lines = [line for line in result.stdout.strip().splitlines() if line.strip()]
    return {
        "passed": result.passed,
        "exit_code": result.exit_code,
        "timed_out": result.timed_out,
        "summary": lines[-1] if lines else "",
    }
