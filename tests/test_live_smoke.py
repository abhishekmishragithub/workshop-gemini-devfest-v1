"""Optional live call. Skipped unless GEMINI_API_KEY or GOOGLE_API_KEY is set."""

import os

import pytest

pytestmark = pytest.mark.live


def test_gemini_replies() -> None:
    key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not key:
        pytest.skip("GEMINI_API_KEY is not set")
    from devfest_agent.runtime import DEFAULT_FIXER
    from google import genai

    client = genai.Client(api_key=key)
    response = client.models.generate_content(
        model=os.environ.get("FIXER_MODEL") or DEFAULT_FIXER,
        contents="Reply with the single word pong.",
    )
    text = (response.text or "").lower()
    assert "pong" in text
