"""Lab 1. The whole agent loop with no framework.

    while budget left:
        reply = model(history)            # Gemini decides
        if no tool calls: done            # it answered
        for each call:
            result = dispatch(call)       # YOUR code runs it (TODO 1)
            history += result             # the model sees what happened

This loop only diagnoses. It gets read-only tools, so it cannot change code.
ADK runs the same loop for you from Lab 2 on.
"""

from __future__ import annotations

import os
from collections.abc import Callable
from dataclasses import dataclass, field

from google.genai import types

from devfest_agent import tools as harness_tools
from devfest_agent.runtime import RETRY

MAX_MODEL_CALLS = 6

READ_ONLY_TOOLS: dict[str, Callable[..., dict]] = {
    "list_project_files": harness_tools.list_project_files,
    "read_project_file": harness_tools.read_project_file,
    "run_project_tests": harness_tools.run_project_tests,
}

TASK = (
    "The ledgerkit tests are failing. Use the tools to run the tests and read the code. "
    "Then answer with one line per root cause: file, what is wrong, what the rule says. "
    "Do not propose code. Batch tool calls when you can."
)


@dataclass
class Call:
    id: str | None
    name: str
    args: dict


@dataclass
class Reply:
    content: types.Content
    calls: list[Call] = field(default_factory=list)
    text: str = ""
    tokens: int = 0


class GeminiBackend:
    """Real Gemini through google-genai. Automatic function calling is OFF:
    the model only proposes calls, and this file decides what runs."""

    def __init__(self, model: str) -> None:
        from google import genai

        self.model = model
        self.client = genai.Client(http_options=types.HttpOptions(retry_options=RETRY))
        self.config = types.GenerateContentConfig(
            tools=list(READ_ONLY_TOOLS.values()),
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
        )

    def generate(self, history: list[types.Content]) -> Reply:
        response = self.client.models.generate_content(model=self.model, contents=history, config=self.config)
        content = response.candidates[0].content
        calls = [Call(c.id, c.name, dict(c.args or {})) for c in (response.function_calls or [])]
        usage = response.usage_metadata
        tokens = (usage.total_token_count or 0) if usage else 0
        return Reply(
            content=content, calls=calls, text=(response.text or "") if not calls else "", tokens=tokens
        )


class ScriptedBackend:
    """Same interface, fixed answers. For rooms with no key or no Wi-Fi."""

    model = "scripted"

    def __init__(self) -> None:
        self.turn = 0

    def generate(self, history: list[types.Content]) -> Reply:
        del history
        self.turn += 1
        if self.turn == 1:
            return _scripted_calls([("run_project_tests", {})])
        if self.turn == 2:
            return _scripted_calls(
                [
                    ("read_project_file", {"relative_path": f"ledgerkit/{n}"})
                    for n in ("money.py", "tax.py", "invoice.py")
                ]
                + [("open_browser", {"url": "http://example.com"})]
            )
        text = (
            "[scripted] ledgerkit/money.py: truncates with float instead of rounding half up to paise.\n"
            "[scripted] ledgerkit/tax.py: uses 9 percent, the rule is 18 percent split into CGST and SGST.\n"
            "[scripted] ledgerkit/invoice.py: subtracts the discount per unit and never validates inputs."
        )
        return Reply(content=types.Content(role="model", parts=[types.Part(text=text)]), text=text)


def run_raw_loop(
    dispatch: Callable[[dict, str, dict], dict],
    backend,
    *,
    say: Callable[[str], None] = print,
) -> dict:
    history = [types.Content(role="user", parts=[types.Part(text=TASK)])]
    tokens = 0
    for step in range(1, MAX_MODEL_CALLS + 1):
        reply = backend.generate(history)
        tokens += reply.tokens
        history.append(reply.content)  # keep the model's own turn, including thought signatures
        if not reply.calls:
            say(f"model call {step}: final answer")
            return {"ok": True, "model_calls": step, "answer": reply.text, "tokens": tokens}
        parts = []
        for call in reply.calls:
            result = dispatch(READ_ONLY_TOOLS, call.name, call.args)
            if not isinstance(result, dict):
                result = {"ok": False, "error": "dispatch must return a dict"}
            say(f"model call {step}: {call.name}({_short(call.args)}) -> {_result_line(result)}")
            parts.append(
                types.Part(
                    function_response=types.FunctionResponse(id=call.id, name=call.name, response=result)
                )
            )
        history.append(types.Content(role="user", parts=parts))
    say(f"stopped: budget of {MAX_MODEL_CALLS} model calls used up")
    return {
        "ok": False,
        "model_calls": MAX_MODEL_CALLS,
        "answer": "",
        "tokens": tokens,
        "error": "budget exhausted",
    }


def make_backend(model: str | None, *, mock: bool):
    if mock:
        return ScriptedBackend()
    return GeminiBackend(model or os.environ.get("FIXER_MODEL") or "gemini-4-hydrogen")


def _scripted_calls(calls: list[tuple[str, dict]]) -> Reply:
    parts = [
        types.Part(function_call=types.FunctionCall(id=f"s{i}", name=n, args=a))
        for i, (n, a) in enumerate(calls)
    ]
    return Reply(
        content=types.Content(role="model", parts=parts),
        calls=[Call(f"s{i}", n, a) for i, (n, a) in enumerate(calls)],
    )


def _short(args: dict) -> str:
    return ", ".join(f"{k}={v!r}" for k, v in args.items())[:80]


def _result_line(result: dict) -> str:
    if result.get("ok") is False:
        return f"REFUSED {result.get('error', '')}"[:100]
    if "passed" in result:
        tail = (result.get("stdout") or "").strip().splitlines()
        return f"passed={result['passed']} {tail[-1] if tail else ''}"
    if "content" in result:
        return f"{len(result['content'])} chars"
    if "files" in result:
        return f"{len(result['files'])} files"
    return str(result)[:80]
