"""Call the reviewer over A2A. The response is parsed as JSON, not executed."""

from __future__ import annotations

import uuid

import httpx
from a2a.client.client import ClientCallContext, ClientConfig
from a2a.client.client_factory import ClientFactory
from a2a.types import Message, Part, Role, SendMessageRequest

from devfest_agent.auth import require_token
from devfest_agent.errors import ReviewError
from devfest_agent.reviewer import ReviewDecision, parse_review_decision

_PROMPT = """Review this unified diff for the DevFest ledgerkit project.
The file path is {path}.
Reply with one JSON object and nothing else:
{{"approved": true or false, "reason": "short reason"}}
Approve only a focused bugfix under ledgerkit. Reject test edits, shell, eval,
exec, subprocess, and network calls.

DIFF:
{diff}
"""


class A2AReviewer:
    """Reviewer client. ``name`` is recorded on each decision."""

    name = "a2a"

    def __init__(self, base_url: str, token: str, *, timeout: float = 120.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.token = require_token(token)
        self.timeout = timeout
        self.calls = 0

    def review(self, *, path: str, diff: str, new_content: str) -> ReviewDecision:
        del new_content
        self.calls += 1
        try:
            text = _run_review(self.base_url, self.token, path, diff, self.timeout)
        except Exception as exc:  # network and protocol failures stay closed
            raise ReviewError(f"A2A reviewer call failed: {exc.__class__.__name__}") from exc
        return parse_review_decision(text, reviewer=self.name)


def _run_review(base_url: str, token: str, path: str, diff: str, timeout: float) -> str:
    import asyncio
    import concurrent.futures

    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(_review_async(base_url, token, path, diff, timeout))
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(lambda: asyncio.run(_review_async(base_url, token, path, diff, timeout))).result()


async def _review_async(base_url: str, token: str, path: str, diff: str, timeout: float) -> str:
    headers = {"Authorization": f"Bearer {token}"}
    async with httpx.AsyncClient(headers=headers, timeout=timeout) as http:
        factory = ClientFactory(ClientConfig(httpx_client=http, streaming=False))
        client = await factory.create_from_url(base_url)
        request = SendMessageRequest(
            message=Message(
                message_id=str(uuid.uuid4()),
                role=Role.ROLE_USER,
                parts=[Part(text=_PROMPT.format(path=path, diff=diff))],
            )
        )
        context = ClientCallContext(service_parameters={"Authorization": f"Bearer {token}"})
        chunks: list[str] = []
        try:
            async for event in client.send_message(request, context=context):
                chunks.append(_event_text(event))
        finally:
            await client.close()
    text = "".join(chunks).strip()
    if not text:
        raise ReviewError("A2A reviewer returned no text")
    return text


def _event_text(event: object) -> str:
    parts: list[str] = []
    message = getattr(event, "message", None)
    if message is not None and getattr(message, "parts", None):
        parts.extend(_part_text(message.parts))
    status = getattr(event, "status_update", None)
    status_message = getattr(status, "message", None) if status is not None else None
    if status_message is not None and getattr(status_message, "parts", None):
        parts.extend(_part_text(status_message.parts))
    artifact = getattr(event, "artifact_update", None)
    artifact_body = getattr(artifact, "artifact", None) if artifact is not None else None
    if artifact_body is not None and getattr(artifact_body, "parts", None):
        parts.extend(_part_text(artifact_body.parts))
    task = getattr(event, "task", None)
    if task is not None:
        status_message = getattr(getattr(task, "status", None), "message", None)
        if status_message is not None and getattr(status_message, "parts", None):
            parts.extend(_part_text(status_message.parts))
        for item in getattr(task, "artifacts", []) or []:
            parts.extend(_part_text(getattr(item, "parts", []) or []))
        for item in getattr(task, "history", []) or []:
            parts.extend(_part_text(getattr(item, "parts", []) or []))
    return "".join(parts)


def _part_text(parts: object) -> list[str]:
    found: list[str] = []
    for part in parts:
        text = getattr(part, "text", "")
        if text:
            found.append(text)
    return found
