"""Static checks applied to a proposed Python file before a reviewer runs.

The model never gets to ``eval`` or ``exec`` this module. ``ast.parse`` only
builds a syntax tree.
"""

from __future__ import annotations

import ast

from devfest_agent.limits import MAX_FILE_BYTES

BANNED_MODULES = frozenset(
    {
        "subprocess",
        "socket",
        "ctypes",
        "pickle",
        "multiprocessing",
        "pty",
        "commands",
        "telnetlib",
        "ftplib",
        "http",
        "urllib",
        "requests",
        "httpx",
        "ssl",
        "webbrowser",
        "shutil",
        "pathlib",
        "importlib",
        "builtins",
        "code",
        "codeop",
    }
)

BANNED_CALLS = frozenset(
    {
        "eval",
        "exec",
        "compile",
        "__import__",
        "getattr",
        "setattr",
        "delattr",
        "globals",
        "locals",
        "vars",
        "breakpoint",
        "input",
        "open",
        "execfile",
    }
)

BANNED_ATTRS = frozenset(
    {
        "system",
        "popen",
        "execv",
        "execve",
        "execl",
        "spawnl",
        "spawnv",
        "remove",
        "unlink",
        "rmdir",
    }
)


def scan_python(source: str) -> tuple[bool, str]:
    """Return ``(allowed, reason)``. ``allowed`` is false for unsafe source."""
    if not isinstance(source, str):
        return False, "patch content must be text"
    encoded = source.encode("utf-8", errors="replace")
    if len(encoded) > MAX_FILE_BYTES:
        return False, "patch is larger than the file limit"
    if "\x00" in source:
        return False, "patch contains a null byte"
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return False, f"syntax error: {exc.msg}"

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if _module_banned(alias.name):
                    return False, f"import of {alias.name} is not allowed"
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            if module and _module_banned(module):
                return False, f"import of {module} is not allowed"
        elif isinstance(node, ast.Call):
            call_name = _call_name(node.func)
            if call_name in BANNED_CALLS:
                return False, f"call to {call_name} is not allowed"
            if isinstance(node.func, ast.Attribute) and node.func.attr in BANNED_ATTRS:
                return False, f"call to .{node.func.attr} is not allowed"
    return True, "static policy passed"


def _module_banned(module: str) -> bool:
    root = module.split(".", 1)[0]
    return root in BANNED_MODULES or module in BANNED_MODULES


def _call_name(func: ast.expr) -> str:
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute):
        return func.attr
    return ""
