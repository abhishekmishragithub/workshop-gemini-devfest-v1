"""Repair session: sandbox copy, gated patches, commit only after green tests."""

from __future__ import annotations

import difflib
import tempfile
from pathlib import Path

from devfest_agent.errors import GuardError, ReviewError
from devfest_agent.limits import DEFAULT_MAX_ITERATIONS, MAX_ITERATIONS_HARD_CAP, MAX_TOOL_CALLS
from devfest_agent.paths import PathGuard
from devfest_agent.policy import scan_python
from devfest_agent.reviewer import ReviewDecision, Reviewer
from devfest_agent.sandbox import SandboxResult, copy_project, run_pytest


class RepairSession:
    """Hold one sandboxed copy of a project.

    ``stage_patch`` writes only inside that copy, and only after the static
    policy and the reviewer both allow it. ``finalize`` copies approved files
    back to the project only when sandbox pytest passes.
    """

    def __init__(
        self,
        project_root: Path,
        reviewer: Reviewer,
        *,
        max_iterations: int = DEFAULT_MAX_ITERATIONS,
    ) -> None:
        self.project_root = Path(project_root).resolve()
        self.reviewer = reviewer
        self.max_iterations = min(max(1, max_iterations), MAX_ITERATIONS_HARD_CAP)
        self.iterations = 0
        self.tool_calls = 0
        self.approvals: dict[str, ReviewDecision] = {}
        self._tmp = tempfile.TemporaryDirectory(prefix="devfest-sandbox-")
        self.sandbox_root = Path(self._tmp.name) / "project"
        copy_project(self.project_root, self.sandbox_root)
        self.guard = PathGuard(self.sandbox_root)

    def close(self) -> None:
        self._tmp.cleanup()

    def __enter__(self) -> RepairSession:
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()

    def list_files(self, relative_dir: str = ".") -> dict:
        """List allowlisted files under the sandbox copy."""
        self._count_tool()
        directory = self._resolve_dir(relative_dir)
        if isinstance(directory, dict):
            return directory
        files: list[str] = []
        for path in sorted(directory.rglob("*")):
            if not path.is_file() or path.is_symlink():
                continue
            relative = path.relative_to(self.sandbox_root).as_posix()
            if any(part.startswith(".") for part in path.relative_to(self.sandbox_root).parts):
                continue
            if path.suffix.lower() in {".py", ".md", ".toml", ".ini", ".txt"}:
                files.append(relative)
        return {"ok": True, "files": files}

    def read_file(self, relative_path: str) -> dict:
        self._count_tool()
        try:
            path = self.guard.resolve_read(relative_path)
        except GuardError as exc:
            return {"ok": False, "error": str(exc)}
        return {"ok": True, "path": relative_path, "content": path.read_text(encoding="utf-8")}

    def run_tests(self) -> dict:
        self._count_tool()
        result = run_pytest(self.sandbox_root)
        return _test_payload(result)

    def stage_patch(self, relative_path: str, new_content: str) -> dict:
        """Review one full-file replacement and maybe write it into the sandbox."""
        self._count_tool()
        if self.iterations >= self.max_iterations:
            return {
                "ok": False,
                "written": False,
                "approved": False,
                "error": f"iteration limit reached ({self.max_iterations})",
            }
        self.iterations += 1
        try:
            path = self.guard.resolve_write(relative_path)
        except GuardError as exc:
            return {"ok": False, "written": False, "approved": False, "error": str(exc)}

        allowed, policy_reason = scan_python(new_content)
        if not allowed:
            return {
                "ok": False,
                "written": False,
                "approved": False,
                "error": policy_reason,
                "reviewer_called": False,
            }

        original = path.read_text(encoding="utf-8")
        diff = _unified(relative_path, original, new_content)
        try:
            decision = self.reviewer.review(path=relative_path, diff=diff, new_content=new_content)
        except ReviewError as exc:
            return {
                "ok": False,
                "written": False,
                "approved": False,
                "error": str(exc),
                "reviewer_called": True,
                "diff": diff,
            }
        if not decision.approved:
            return {
                "ok": False,
                "written": False,
                "approved": False,
                "error": decision.reason,
                "reviewer": decision.reviewer,
                "reviewer_called": True,
                "diff": diff,
            }

        path.write_text(new_content, encoding="utf-8")
        self.approvals[relative_path] = decision
        return {
            "ok": True,
            "written": True,
            "approved": True,
            "reviewer": decision.reviewer,
            "reviewer_called": True,
            "diff": diff,
            "message": "patch written to the sandbox only",
        }

    def finalize(self) -> dict:
        """Copy approved sandbox files back when pytest passes."""
        result = run_pytest(self.sandbox_root)
        if not result.passed:
            return {
                "ok": False,
                "committed": False,
                "error": "sandbox tests are still failing, so nothing was committed",
                "tests": _test_payload(result),
            }
        committed: list[str] = []
        project_guard = PathGuard(self.project_root)
        for relative, decision in self.approvals.items():
            if not decision.approved:
                continue
            source = self.guard.resolve_write(relative)
            target = project_guard.resolve_write(relative)
            temporary = target.with_suffix(target.suffix + ".devfest-tmp")
            temporary.write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
            temporary.replace(target)
            committed.append(relative)
        return {"ok": True, "committed": True, "files": committed, "tests": _test_payload(result)}

    def _count_tool(self) -> None:
        self.tool_calls += 1
        if self.tool_calls > MAX_TOOL_CALLS:
            raise GuardError(f"tool call limit reached ({MAX_TOOL_CALLS})")

    def _resolve_dir(self, relative_dir: str) -> Path | dict:
        if relative_dir in {"", "."}:
            return self.sandbox_root
        try:
            raw = Path(relative_dir)
            if raw.is_absolute() or ".." in raw.parts or any(part.startswith(".") for part in raw.parts):
                raise GuardError("path traversal is blocked")
            candidate = (self.sandbox_root / raw).resolve()
            if not candidate.is_relative_to(self.sandbox_root) or not candidate.is_dir():
                raise GuardError("directory is outside the project or does not exist")
            if candidate.is_symlink():
                raise GuardError("symlink directories are blocked")
            return candidate
        except GuardError as exc:
            return {"ok": False, "error": str(exc)}


def _unified(relative_path: str, original: str, new_content: str) -> str:
    diff = difflib.unified_diff(
        original.splitlines(keepends=True),
        new_content.splitlines(keepends=True),
        fromfile=f"a/{relative_path}",
        tofile=f"b/{relative_path}",
    )
    return "".join(diff)


def _test_payload(result: SandboxResult) -> dict:
    return {
        "passed": result.passed,
        "exit_code": result.exit_code,
        "timed_out": result.timed_out,
        "network_namespace": result.network_namespace,
        "stdout": result.stdout,
        "stderr": result.stderr,
    }
