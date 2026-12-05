from devfest_agent.policy import scan_python

SAFE = """\
from decimal import Decimal

def round_rupees(amount: str) -> str:
    return str(Decimal(amount))
"""


def test_safe_library_code_is_allowed() -> None:
    allowed, reason = scan_python(SAFE)
    assert allowed, reason


def test_eval_exec_and_shell_are_blocked() -> None:
    blocked = [
        "eval('1')\n",
        "exec('1')\n",
        "import subprocess\nsubprocess.run(['ls'])\n",
        "import os\nos.system('ls')\n",
        "import socket\n",
        "open('x')\n",
        "__import__('os')\n",
    ]
    for source in blocked:
        allowed, reason = scan_python(source)
        assert not allowed, source
        assert reason


def test_syntax_error_is_blocked() -> None:
    allowed, reason = scan_python("def (\n")
    assert not allowed
    assert "syntax" in reason
