"""Tools the fixer agent is allowed to call.

There is no tool that writes the real project. ``stage_patch`` can change only
the sandbox, and only after policy and the reviewer agree.
"""

from __future__ import annotations

import os
from pathlib import Path

from devfest_agent.a2a_client import A2AReviewer
from devfest_agent.reviewer import LocalPolicyReviewer, Reviewer
from devfest_agent.session import RepairSession

_SESSION: RepairSession | None = None


def get_session() -> RepairSession:
    """Return the process-wide session, creating it from the environment once."""
    global _SESSION
    if _SESSION is None:
        root = Path(os.environ.get("PROJECT_ROOT", "starter")).resolve()
        _SESSION = RepairSession(root, reviewer=reviewer_from_env())
    return _SESSION


def set_session(session: RepairSession | None) -> None:
    """Install a session. Tests use this so they do not touch the default project."""
    global _SESSION
    _SESSION = session


def reviewer_from_env() -> Reviewer:
    """Build the reviewer the tools will call.

    The live path requires ``A2A_REVIEWER_URL`` and ``A2A_AUTH_TOKEN``.
    ``DEVFEST_ALLOW_LOCAL_REVIEWER=1`` selects the offline policy reviewer.
    Anything else fails closed inside ``stage_patch``.
    """
    if os.environ.get("DEVFEST_ALLOW_LOCAL_REVIEWER") == "1":
        return LocalPolicyReviewer()
    url = os.environ.get("A2A_REVIEWER_URL", "").strip()
    token = os.environ.get("A2A_AUTH_TOKEN", "").strip()
    if url and token:
        return A2AReviewer(url, token)
    return _UnavailableReviewer()


class _UnavailableReviewer:
    name = "unavailable"

    def review(self, *, path: str, diff: str, new_content: str):
        from devfest_agent.errors import ReviewError

        del path, diff, new_content
        raise ReviewError("A2A reviewer is not configured. Set A2A_REVIEWER_URL and A2A_AUTH_TOKEN.")


def list_project_files(relative_dir: str = ".") -> dict:
    """List allowlisted files in the sandboxed project copy.

    Args:
        relative_dir: Directory relative to the project root. Use "." for the root.

    Returns:
        A dict with ok and files, or ok false and error.
    """
    return get_session().list_files(relative_dir)


def read_project_file(relative_path: str) -> dict:
    """Read one allowlisted text file from the sandboxed project copy.

    Args:
        relative_path: File path relative to the project root, such as ledgerkit/tax.py.

    Returns:
        A dict with ok and content, or ok false and error.
    """
    return get_session().read_file(relative_path)


def run_project_tests() -> dict:
    """Run pytest in the sandbox. This does not use a host shell.

    Returns:
        A dict with passed, exit_code, stdout, and stderr.
    """
    return get_session().run_tests()


def stage_patch(relative_path: str, new_content: str) -> dict:
    """Propose a full-file replacement. The sandbox changes only if the reviewer approves.

    Args:
        relative_path: Existing ledgerkit Python file, such as ledgerkit/tax.py.
        new_content: The complete new source of that file.

    Returns:
        A dict with written true only when the patch was accepted into the sandbox.
    """
    return get_session().stage_patch(relative_path, new_content)
