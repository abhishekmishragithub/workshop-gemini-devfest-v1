"""Expose the reviewer over A2A, bound to localhost unless explicitly overridden."""

from __future__ import annotations

import os

import uvicorn
from google.adk.a2a.utils.agent_to_a2a import to_a2a
from google.adk.agents.base_agent import BaseAgent
from starlette.applications import Starlette

from devfest_agent.agents import build_reviewer_agent
from devfest_agent.auth import BearerTokenMiddleware, bind_host, require_token
from devfest_agent.runtime import load_env, make_model, reviewer_model_name


def build_reviewer_app(
    *,
    token: str,
    host: str = "127.0.0.1",
    port: int = 8765,
    agent: BaseAgent | None = None,
) -> Starlette:
    """Return the A2A app with bearer auth in front of every route.

    ``to_a2a`` builds the agent card from the ADK agent during startup.
    The card's security metadata is not enforced by ADK, so this app adds
    ``BearerTokenMiddleware``.
    """
    checked = require_token(token)
    bind_host(host)
    app = to_a2a(
        agent or build_reviewer_agent(make_model(reviewer_model_name())),
        host=host,
        port=port,
        protocol="http",
    )
    app.add_middleware(BearerTokenMiddleware, token=checked)
    return app


def main() -> None:
    """Run the reviewer. Requires ``A2A_AUTH_TOKEN``. Defaults to 127.0.0.1."""
    load_env()
    token = require_token(os.environ.get("A2A_AUTH_TOKEN"))
    host = bind_host(os.environ.get("A2A_BIND_HOST"))
    port = int(os.environ.get("PORT") or os.environ.get("A2A_PORT", "8765"))
    app = build_reviewer_app(token=token, host=host, port=port)
    uvicorn.run(app, host=host, port=port, log_level="info")


if __name__ == "__main__":
    main()
