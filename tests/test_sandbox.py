import shutil
from pathlib import Path

import pytest
from devfest_agent.errors import GuardError
from devfest_agent.sandbox import build_child_env, copy_project, network_is_blocked, run_pytest

ROOT = Path(__file__).resolve().parents[1]


def test_sandbox_pytest_reports_starter_failures(tmp_path: Path) -> None:
    project = tmp_path / "starter"
    shutil.copytree(ROOT / "starter", project)
    report = run_pytest(project)
    assert report.passed is False
    assert report.exit_code != 0
    assert "failed" in report.stdout.lower() or report.exit_code == 1


def test_network_is_blocked(tmp_path: Path) -> None:
    project = tmp_path / "project"
    project.mkdir()
    assert network_is_blocked(project)


def test_copy_skips_hidden_and_symlinks(tmp_path: Path) -> None:
    source = tmp_path / "src"
    source.mkdir()
    (source / "keep.py").write_text("x = 1\n", encoding="utf-8")
    (source / ".env").write_text("GEMINI_API_KEY=nope\n", encoding="utf-8")
    outside = tmp_path / "outside.txt"
    outside.write_text("secret", encoding="utf-8")
    (source / "link.py").symlink_to(outside)
    destination = tmp_path / "copy"
    copy_project(source, destination)
    assert (destination / "keep.py").is_file()
    assert not (destination / ".env").exists()
    assert not (destination / "link.py").exists()


def test_child_env_drops_secrets() -> None:
    built = build_child_env(
        {
            "PATH": "/usr/bin",
            "GEMINI_API_KEY": "not-a-real-key",
            "A2A_AUTH_TOKEN": "not-a-real-token",
        }
    )
    assert built["PATH"] == "/usr/bin"
    assert "GEMINI_API_KEY" not in built
    assert "A2A_AUTH_TOKEN" not in built


def test_environment_rejects_shell_strings(tmp_path: Path) -> None:
    from devfest_agent.adk_env import allowlisted_argv

    with pytest.raises(GuardError):
        allowlisted_argv("echo hi; rm -rf /", tmp_path)


def test_runner_does_not_use_shell() -> None:
    import ast

    source = (ROOT / "devfest_agent" / "sandbox.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    shell_flags = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        for keyword in node.keywords:
            if keyword.arg == "shell" and isinstance(keyword.value, ast.Constant):
                shell_flags.append(keyword.value.value)
    assert shell_flags
    assert all(flag is False for flag in shell_flags)
