"""Resolve project-relative paths and refuse traversal."""

from __future__ import annotations

from pathlib import Path

from devfest_agent.errors import GuardError
from devfest_agent.limits import MAX_FILE_BYTES

READ_SUFFIXES = frozenset({".py", ".md", ".toml", ".ini", ".txt"})
WRITE_PREFIX = "ledgerkit/"


class PathGuard:
    """Allow reads of text files and writes of existing ``ledgerkit/*.py`` files."""

    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        if not self.root.is_dir():
            raise GuardError(f"project root is not a directory: {self.root}")

    def resolve_read(self, relative: str) -> Path:
        path = self._resolve(relative)
        if path.suffix.lower() not in READ_SUFFIXES:
            raise GuardError("file type is not allowlisted for reading")
        if not path.is_file() or path.is_symlink():
            raise GuardError("read target must be a regular file")
        if path.stat().st_size > MAX_FILE_BYTES:
            raise GuardError("file is larger than the read limit")
        return path

    def resolve_write(self, relative: str) -> Path:
        path = self._resolve(relative)
        relative_posix = path.relative_to(self.root).as_posix()
        if not relative_posix.startswith(WRITE_PREFIX) or path.suffix != ".py":
            raise GuardError("writes are limited to existing ledgerkit Python files")
        if path.is_symlink() or not path.is_file():
            raise GuardError("write target must be an existing regular file")
        return path

    def _resolve(self, relative: str) -> Path:
        if not isinstance(relative, str) or not relative.strip():
            raise GuardError("path must be a non-empty relative path")
        raw = Path(relative)
        if raw.is_absolute() or ".." in raw.parts:
            raise GuardError("path traversal is blocked")
        if any(part.startswith(".") or part in {"", "."} for part in raw.parts):
            raise GuardError("hidden paths are blocked")
        candidate = (self.root / raw).resolve()
        if not candidate.is_relative_to(self.root):
            raise GuardError("path escapes the project root")
        return candidate
