import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLOUD = ROOT / "cloud"


def test_cloud_scripts_stay_private() -> None:
    text = "\n".join(path.read_text(encoding="utf-8") for path in CLOUD.rglob("*.sh"))
    assert "--no-allow-unauthenticated" in text
    assert "allUsers" not in text
    assert "allAuthenticatedUsers" not in text
    assert "roles/owner" not in text
    assert "roles/editor" not in text
    assert "--max-instances 1" in text
    assert "bash -c" not in text
    keyless = "\n".join(p.read_text(encoding="utf-8") for p in CLOUD.rglob("*.sh") if p.name != "deploy_own.sh")
    assert "GEMINI_API_KEY" not in keyless, "the workshop path uses Vertex AI through a service account, not a key"


def test_own_project_lane_keeps_the_key_in_secret_manager() -> None:
    text = (CLOUD / "deploy_own.sh").read_text(encoding="utf-8")
    assert "--no-allow-unauthenticated" in text
    assert "--set-secrets \"GEMINI_API_KEY=" in text
    assert "GEMINI_API_KEY=${KEY}" not in text
    assert "roles/secretmanager.secretAccessor" in text


def test_cloud_scripts_parse() -> None:
    import subprocess

    for script in CLOUD.rglob("*.sh"):
        completed = subprocess.run(["bash", "-n", str(script)], capture_output=True, text=True, check=False)
        assert completed.returncode == 0, (script, completed.stderr)


def test_package_does_not_eval_or_exec() -> None:
    banned = {"eval", "exec"}
    for path in [
        *(ROOT / "devfest_agent").rglob("*.py"),
        *(ROOT / "workshop").rglob("*.py"),
        *(ROOT / "cloud").rglob("*.py"),
    ]:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                assert node.func.id not in banned, path


def test_agents_construct_without_a_key(monkeypatch) -> None:
    monkeypatch.delenv("FIXER_MODEL", raising=False)
    monkeypatch.delenv("REVIEWER_MODEL", raising=False)
    from devfest_agent.agents import build_fixer_agent, build_reviewer_agent

    fixer = build_fixer_agent()
    reviewer = build_reviewer_agent()
    assert fixer.model == "gemini-4-hydrogen"
    assert reviewer.model == "gemini-3.8-flash"
    assert len(fixer.tools) == 4
    assert not reviewer.tools
