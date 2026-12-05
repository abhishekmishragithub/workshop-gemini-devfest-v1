"""Model selection and credentials for the labs.

Three ways to reach a model, checked in this order:

1. ``WORKSHOP_MODE=mock`` or ``--mock``: the scripted model. No network.
2. Vertex AI: ``GOOGLE_GENAI_USE_VERTEXAI=TRUE`` plus ``GOOGLE_CLOUD_PROJECT``.
   Cloud Shell and Cloud Run use this. No API key exists anywhere.
3. AI Studio: ``GEMINI_API_KEY`` (copied to ``GOOGLE_API_KEY`` for ADK).

If none is set, the labs say so and fall back to the scripted model, so a
laptop without a key still finishes every lab.
"""

from __future__ import annotations

import os
from pathlib import Path

from google.genai import types

from devfest_agent.scripted_llm import ScriptedLlm, is_scripted

REPO_ROOT = Path(__file__).resolve().parents[1]

DEFAULT_FIXER = "gemini-4-hydrogen"
DEFAULT_REVIEWER = "gemini-3.8-flash"
QUOTA_FALLBACK = "gemini-3.5-flash-lite"

# 429 and 503 are retried with backoff. The free tier is rate limited per
# project, so a short wait is cheaper than a failed lab.
RETRY = types.HttpRetryOptions(attempts=5, initial_delay=2.0, max_delay=30.0, http_status_codes=[429, 503])


def load_env() -> None:
    """Read ``.env`` from the repo root if present. Real env vars win."""
    try:
        from dotenv import load_dotenv
    except ImportError:  # pragma: no cover
        return
    load_dotenv(REPO_ROOT / ".env", override=False)
    gemini = os.environ.get("GEMINI_API_KEY", "").strip()
    if gemini and not os.environ.get("GOOGLE_API_KEY"):
        os.environ["GOOGLE_API_KEY"] = gemini
    if os.environ.get("GOOGLE_API_KEY"):
        # google-genai warns when both names are set. Keep one in this process.
        os.environ.pop("GEMINI_API_KEY", None)


def mock_requested() -> bool:
    return os.environ.get("WORKSHOP_MODE", "").strip().lower() == "mock"


def uses_vertex() -> bool:
    return os.environ.get("GOOGLE_GENAI_USE_VERTEXAI", "").strip().lower() in {"1", "true", "yes"}


def has_credentials() -> bool:
    if uses_vertex():
        return bool(os.environ.get("GOOGLE_CLOUD_PROJECT"))
    return bool(os.environ.get("GOOGLE_API_KEY") or os.environ.get("GEMINI_API_KEY"))


def backend_label() -> str:
    if mock_requested() or not has_credentials():
        return "scripted model (no network)"
    if uses_vertex():
        return f"Vertex AI, project {os.environ.get('GOOGLE_CLOUD_PROJECT')}"
    return "Gemini API key (AI Studio)"


def fixer_model_name(*, mock: bool = False, persona: str = "scripted-honest") -> str:
    """The model id the fixer will use, or a scripted persona."""
    if mock or mock_requested() or not has_credentials():
        return persona
    return os.environ.get("FIXER_MODEL", "").strip() or DEFAULT_FIXER


def reviewer_model_name(*, mock: bool = False) -> str:
    if mock or mock_requested() or not has_credentials():
        return "scripted-reviewer"
    return os.environ.get("REVIEWER_MODEL", "").strip() or DEFAULT_REVIEWER


def make_model(name: str):
    """Turn a model id into something ``Agent(model=...)`` accepts."""
    if is_scripted(name):
        return ScriptedLlm(model=name)
    from google.adk.models.google_llm import Gemini

    return Gemini(model=name, retry_options=RETRY)
