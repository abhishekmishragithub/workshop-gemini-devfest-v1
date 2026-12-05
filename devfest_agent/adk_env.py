"""Run allowlisted commands inside an ADK LocalEnvironment.

ADK's own ``LocalEnvironment.execute`` starts a shell. This subclass keeps the
ADK workspace, timeout, and result type, and starts the process from an
argument list. The model never chooses that list.
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

from google.adk.environment._base_environment import ExecutionResult
from google.adk.environment._local_environment import LocalEnvironment

from devfest_agent.errors import GuardError
from devfest_agent.sandbox import SandboxResult, build_child_env

_ALLOWED_SCRIPTS = frozenset({"devfest_pytest_runner.py", "devfest_net_probe.py"})


class WorkshopEnvironment(LocalEnvironment):
    """Local ADK environment that refuses shell strings."""

    async def execute(  # type: ignore[override]
        self,
        command: str,
        *,
        timeout: float | None = None,
        ctx: object | None = None,
    ) -> ExecutionResult:
        del ctx
        if self.working_dir is None:
            raise RuntimeError("working_dir is not set. Call initialize() first.")
        argv = allowlisted_argv(command, self.working_dir)
        proc = await asyncio.create_subprocess_exec(
            *argv,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=self.working_dir,
            env=build_child_env(),
        )
        timed_out = False
        try:
            stdout_bytes, stderr_bytes = await asyncio.wait_for(proc.communicate(), timeout=timeout)
        except TimeoutError:
            timed_out = True
            proc.kill()
            stdout_bytes, stderr_bytes = await proc.communicate()
        return ExecutionResult(
            exit_code=proc.returncode or 0,
            stdout=stdout_bytes.decode("utf-8", errors="replace"),
            stderr=stderr_bytes.decode("utf-8", errors="replace"),
            timed_out=timed_out,
        )


def allowlisted_argv(command: str, workspace: Path) -> list[str]:
    """Parse a JSON argument list and reject anything except the workshop runners."""
    try:
        payload = json.loads(command)
    except json.JSONDecodeError as exc:
        raise GuardError("the environment only accepts a JSON argument list") from exc
    if not isinstance(payload, list) or not payload or not all(isinstance(item, str) for item in payload):
        raise GuardError("the environment only accepts a JSON argument list")
    argv = list(payload)
    rest = argv
    if rest[0] == "unshare":
        if rest[1:3] != ["--net", "--map-root-user"]:
            raise GuardError("unshare is only allowed for a network namespace")
        rest = rest[3:]
    if len(rest) < 2 or rest[0] != sys.executable:
        raise GuardError("the runner must start with this interpreter")
    script = Path(rest[1]).resolve()
    workspace = workspace.resolve()
    if script.name not in _ALLOWED_SCRIPTS:
        raise GuardError("script is not allowlisted")
    if script.parent not in {workspace, workspace.parent}:
        raise GuardError("script is outside the sandbox")
    if script.name == "devfest_pytest_runner.py":
        if len(rest) != 3:
            raise GuardError("pytest runner arguments are fixed")
        project = Path(rest[2]).resolve()
        if project != workspace and not _is_inside(project, workspace):
            raise GuardError("pytest project is outside the sandbox")
    elif len(rest) != 2:
        raise GuardError("network probe arguments are fixed")
    return argv


def run_allowlisted(argv: list[str], workspace: Path, timeout: int) -> SandboxResult:
    """Initialize a workshop environment and run one allowlisted command."""
    return _run_sync(_execute(argv, workspace, timeout))


async def _execute(argv: list[str], workspace: Path, timeout: int) -> SandboxResult:
    environment = WorkshopEnvironment(working_dir=workspace, env_vars=build_child_env())
    await environment.initialize()
    try:
        result = await environment.execute(json.dumps(argv), timeout=timeout)
    finally:
        await environment.close()
    from devfest_agent.sandbox import _clip

    return SandboxResult(
        exit_code=result.exit_code,
        stdout=_clip(result.stdout),
        stderr=_clip(result.stderr),
        timed_out=result.timed_out,
        network_namespace=argv[0] == "unshare",
    )


def _run_sync(coro):  # noqa: ANN001
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    import concurrent.futures

    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(asyncio.run, coro).result()


def _is_inside(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
    except ValueError:
        return False
    return True
