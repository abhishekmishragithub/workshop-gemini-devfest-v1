"""Bearer-token gate for the A2A reviewer. Localhost binding is the default."""

from __future__ import annotations

import os
import secrets

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from devfest_agent.limits import MIN_AUTH_TOKEN_LENGTH

LOCAL_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})


def require_token(raw: str | None) -> str:
    """Return a token that is long enough to be worth comparing."""
    token = (raw or "").strip()
    if len(token) < MIN_AUTH_TOKEN_LENGTH:
        raise ValueError(f"A2A_AUTH_TOKEN must be at least {MIN_AUTH_TOKEN_LENGTH} characters")
    return token


def bind_host(raw: str | None = None) -> str:
    """Return the bind host. Non-local binds require an explicit opt-in."""
    host = (raw if raw is not None else os.environ.get("A2A_BIND_HOST", "127.0.0.1")).strip()
    if not host:
        host = "127.0.0.1"
    if host in LOCAL_HOSTS:
        return host
    if os.environ.get("A2A_ALLOW_NONLOCAL_BIND") == "1":
        return host
    raise ValueError("refusing to bind a non-local host; set A2A_ALLOW_NONLOCAL_BIND=1 to override")


class BearerTokenMiddleware(BaseHTTPMiddleware):
    """Require ``Authorization: Bearer <token>`` on every request."""

    def __init__(self, app, token: str) -> None:  # noqa: ANN001
        super().__init__(app)
        self._token = require_token(token)

    async def dispatch(self, request: Request, call_next) -> Response:  # noqa: ANN001
        header = request.headers.get("authorization", "")
        prefix = "Bearer "
        presented = header[len(prefix) :] if header.startswith(prefix) else ""
        if not presented or not secrets.compare_digest(presented, self._token):
            return JSONResponse({"error": "unauthorized"}, status_code=401)
        return await call_next(request)
