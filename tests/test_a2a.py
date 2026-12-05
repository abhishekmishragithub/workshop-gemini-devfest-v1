import socket
import threading
import time

import httpx
import pytest
import uvicorn
from devfest_agent.a2a_client import A2AReviewer
from devfest_agent.a2a_server import build_reviewer_app
from devfest_agent.auth import bind_host, require_token
from devfest_agent.reviewer import parse_review_decision
from google.adk.agents.base_agent import BaseAgent
from google.adk.events.event import Event
from google.genai import types

TOKEN = "workshop-token-0123456789"
DECISION = {"approved": True}


class ScriptedReviewer(BaseAgent):
    """Reviewer stand-in that returns JSON and does not call a model."""

    async def _run_async_impl(self, ctx):  # noqa: ANN001
        approved = DECISION["approved"]
        payload = '{"approved": %s, "reason": "scripted decision"}' % ("true" if approved else "false")
        yield Event(
            author=self.name,
            invocation_id=ctx.invocation_id,
            content=types.Content(role="model", parts=[types.Part(text=payload)]),
        )


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _serve(app, port: int) -> uvicorn.Server:
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.time() + 10
    while time.time() < deadline:
        if server.started:
            return server
        time.sleep(0.05)
    raise RuntimeError("reviewer server did not start")


def test_token_and_bind_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(ValueError):
        require_token("short")
    assert require_token(TOKEN) == TOKEN
    monkeypatch.delenv("A2A_ALLOW_NONLOCAL_BIND", raising=False)
    assert bind_host(None) == "127.0.0.1"
    assert bind_host("localhost") == "localhost"
    with pytest.raises(ValueError):
        bind_host("0.0.0.0")
    monkeypatch.setenv("A2A_ALLOW_NONLOCAL_BIND", "1")
    assert bind_host("0.0.0.0") == "0.0.0.0"


def test_parse_decision_does_not_execute_text() -> None:
    decision = parse_review_decision(
        'note\n{"approved": false, "reason": "eval(\'nope\') is text"}',
        reviewer="test",
    )
    assert decision.approved is False
    assert "eval" in decision.reason
    bad = parse_review_decision("approved = True", reviewer="test")
    assert bad.approved is False


def test_a2a_requires_bearer_and_honors_decision() -> None:
    port = _free_port()
    agent = ScriptedReviewer(name="scripted_reviewer", description="test reviewer")
    app = build_reviewer_app(token=TOKEN, host="127.0.0.1", port=port, agent=agent)
    server = _serve(app, port)
    base = f"http://127.0.0.1:{port}"
    try:
        unauthenticated = httpx.get(f"{base}/.well-known/agent-card.json", timeout=5)
        assert unauthenticated.status_code == 401
        card = httpx.get(
            f"{base}/.well-known/agent-card.json",
            headers={"Authorization": f"Bearer {TOKEN}"},
            timeout=5,
        )
        assert card.status_code == 200
        body = card.json()
        assert "scripted_reviewer" in card.text or body.get("name") == "scripted_reviewer"

        DECISION["approved"] = False
        reviewer = A2AReviewer(base, TOKEN, timeout=30)
        rejected = reviewer.review(path="ledgerkit/tax.py", diff="--- a\n+++ b\n", new_content="x = 1\n")
        assert rejected.approved is False

        DECISION["approved"] = True
        approved = reviewer.review(path="ledgerkit/tax.py", diff="--- a\n+++ b\n", new_content="x = 1\n")
        assert approved.approved is True
        assert approved.reviewer == "a2a"
    finally:
        server.should_exit = True
