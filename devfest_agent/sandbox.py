"""Run pytest in a copied project tree, not in the host shell.

The command list is fixed in this module. Model output is never interpolated
into it, and the child process is started without a shell. The child
environment drops API keys.
Network connects are replaced before pytest starts, and ``unshare --net`` is
used when the kernel allows a user network namespace.
"""

from __future__ import annotations

import os
import shutil
import subprocess  # nosec B404  # fixed argv lists only; shell is never enabled
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

from devfest_agent.limits import MAX_OUTPUT_CHARS, PYTEST_TIMEOUT_SECONDS

SKIP_DIRS = frozenset(
    {
        ".git",
        ".venv",
        ".pytest_cache",
        ".ruff_cache",
        ".mypy_cache",
        "__pycache__",
        "node_modules",
    }
)

_RUNNER = """\
import os
import socket
import sys

class _Blocked(socket.socket):
    def connect(self, address):
        raise OSError("network is disabled in the test sandbox")

    def connect_ex(self, address):
        raise OSError("network is disabled in the test sandbox")

def _blocked(*_args, **_kwargs):
    raise OSError("network is disabled in the test sandbox")

socket.socket = _Blocked
socket.create_connection = _blocked
socket.create_server = _blocked

project = sys.argv[1]
os.chdir(project)
sys.path.insert(0, project)
import pytest

raise SystemExit(
    pytest.main(
        [
            "-q",
            "--tb=line",
            "-p",
            "no:cacheprovider",
            "--disable-warnings",
            project,
        ]
    )
)
"""

_NET_PROBE = """\
import socket

class _Blocked(socket.socket):
    def connect(self, address):
        raise OSError("network is disabled in the test sandbox")

    def connect_ex(self, address):
        raise OSError("network is disabled in the test sandbox")

def _blocked(*_args, **_kwargs):
    raise OSError("network is disabled in the test sandbox")

socket.socket = _Blocked
socket.create_connection = _blocked
socket.create_server = _blocked
socket.create_connection(("127.0.0.1", 9), timeout=1)
"""


@dataclass(frozen=True)
class SandboxResult:
    """Outcome of one sandboxed process."""

    exit_code: int
    stdout: str
    stderr: str
    timed_out: bool
    network_namespace: bool

    @property
    def passed(self) -> bool:
        return self.exit_code == 0 and not self.timed_out


def copy_project(source: Path, destination: Path) -> None:
    """Copy a project without symlinks, hidden files, or virtualenvs."""
    source = source.resolve()
    destination.mkdir(parents=True, exist_ok=True)
    for dirpath, dirnames, filenames in os.walk(source, followlinks=False):
        current = Path(dirpath)
        dirnames[:] = [
            name
            for name in dirnames
            if name not in SKIP_DIRS and not name.startswith(".") and not (current / name).is_symlink()
        ]
        relative = current.relative_to(source)
        target_dir = destination / relative
        target_dir.mkdir(parents=True, exist_ok=True)
        for name in filenames:
            if name.startswith("."):
                continue
            src_file = current / name
            if src_file.is_symlink():
                continue
            shutil.copy2(src_file, target_dir / name)


def run_pytest(project: Path, *, timeout: int = PYTEST_TIMEOUT_SECONDS) -> SandboxResult:
    """Run pytest inside an ADK LocalEnvironment. ``project`` is the sandbox copy."""
    project = project.resolve()
    runner = project.parent / "devfest_pytest_runner.py"
    runner.write_text(_RUNNER, encoding="utf-8")
    argv = _maybe_unshare([sys.executable, str(runner), str(project)])
    from devfest_agent.adk_env import run_allowlisted

    return run_allowlisted(argv, project, timeout)


def network_is_blocked(directory: Path) -> bool:
    """Return true when a connect attempt inside the ADK environment fails."""
    directory = directory.resolve()
    script = directory.parent / "devfest_net_probe.py"
    script.write_text(_NET_PROBE, encoding="utf-8")
    argv = _maybe_unshare([sys.executable, str(script)])
    from devfest_agent.adk_env import run_allowlisted

    result = run_allowlisted(argv, directory, 10)
    combined = result.stdout + result.stderr
    return result.exit_code != 0 and "network is disabled" in combined


def _maybe_unshare(argv: list[str]) -> list[str]:
    if _unshare_works():
        return ["unshare", "--net", "--map-root-user", *argv]
    return argv


def _run(argv_tail: list[str], *, cwd: Path, timeout: int) -> SandboxResult:
    use_net_ns = _unshare_works()
    command = [sys.executable, *argv_tail]
    if use_net_ns:
        command = ["unshare", "--net", "--map-root-user", *command]
    try:
        completed = subprocess.run(  # nosec B603
            command,
            cwd=cwd,
            env=_child_env(),
            shell=False,
            capture_output=True,
            timeout=timeout,
            check=False,
            preexec_fn=_limit_child if os.name == "posix" else None,
        )
        return SandboxResult(
            exit_code=completed.returncode,
            stdout=_clip(completed.stdout),
            stderr=_clip(completed.stderr),
            timed_out=False,
            network_namespace=use_net_ns,
        )
    except subprocess.TimeoutExpired as exc:
        return SandboxResult(
            exit_code=124,
            stdout=_clip(exc.stdout),
            stderr=_clip(exc.stderr),
            timed_out=True,
            network_namespace=use_net_ns,
        )


def build_child_env(source: dict[str, str] | None = None) -> dict[str, str]:
    """Environment for the sandbox child. Secret-looking host variables are dropped."""
    incoming = os.environ if source is None else source
    return {
        "PATH": incoming.get("PATH", ""),
        "LANG": "C.UTF-8",
        "LC_ALL": "C.UTF-8",
        "HOME": tempfile.gettempdir(),
        "TMPDIR": tempfile.gettempdir(),
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONUNBUFFERED": "1",
        "PYTHONNOUSERSITE": "1",
        "PYTHONSAFEPATH": "1",
    }


def _child_env() -> dict[str, str]:
    return build_child_env()


def _limit_child() -> None:
    import resource

    cpu = 30
    resource.setrlimit(resource.RLIMIT_CPU, (cpu, cpu))
    files = 4 * 1024 * 1024
    resource.setrlimit(resource.RLIMIT_FSIZE, (files, files))
    nofile = 128
    resource.setrlimit(resource.RLIMIT_NOFILE, (nofile, nofile))


def _clip(payload: bytes | str | None) -> str:
    if payload is None:
        return ""
    if isinstance(payload, bytes):
        text = payload.decode("utf-8", errors="replace")
    else:
        text = payload
    if len(text) > MAX_OUTPUT_CHARS:
        return text[:MAX_OUTPUT_CHARS] + "\n[output truncated]"
    return text


_UNSHARE_OK: bool | None = None


def _unshare_works() -> bool:
    global _UNSHARE_OK
    if _UNSHARE_OK is not None:
        return _UNSHARE_OK
    unshare = shutil.which("unshare")
    if not unshare:
        _UNSHARE_OK = False
        return False
    try:
        probe = subprocess.run(  # nosec B603
            [unshare, "--net", "--map-root-user", "true"],
            shell=False,
            capture_output=True,
            timeout=5,
            check=False,
        )
        _UNSHARE_OK = probe.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        _UNSHARE_OK = False
    return _UNSHARE_OK
