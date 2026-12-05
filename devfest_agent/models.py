"""Model ids for the workshop.

Checked on 2026-11-22 against PyPI and the Gemini pricing pages.

* ``google-adk`` 2.15.0 requires ``google-genai<3,>=2.34``. The locked
  ``google-genai`` is 2.34.0. ``google-genai`` 3.x is not compatible with this
  ADK release, so it is not pinned.
* ``a2a-sdk`` 1.3.1 is the current stable release and is inside ADK's range.
* Prices are paid Standard, USD per 1,000,000 tokens.
* ``gemini-4-carbon`` and ``gemini-4-argon`` have no free tier. On 2026-12-01
  their paid rates double. The workshop is 2026-12-05, so the table stores the
  later rate.
* ``gemini-4-hydrogen`` is on the free tier. Paid Standard is a flat
  $1.50 input and $7.50 output.
* ``gemini-3.8-flash`` and ``gemini-3.5-flash-lite`` stay on the free tier and
  are the fallback when a key cannot call Gemini 4.

Sources
https://ai.google.dev/gemini-api/docs/pricing
https://aistudio.google.com/docs/pricing
https://pypi.org/project/google-adk/
https://pypi.org/project/a2a-sdk/
https://pypi.org/project/google-genai/
"""

from __future__ import annotations

import os
import re

_MODEL_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,80}$")

# role -> (env var, free-tier model, paid-tier model)
_ROLES: dict[str, tuple[str, str, str]] = {
    "fixer": ("FIXER_MODEL", "gemini-4-hydrogen", "gemini-4-hydrogen"),
    "reviewer": ("REVIEWER_MODEL", "gemini-3.8-flash", "gemini-4-argon"),
}

# Paid Standard USD per 1M tokens on the workshop day, 2026-12-05.
TOKEN_PRICES_USD_PER_MILLION: dict[str, dict[str, float | str | bool]] = {
    "gemini-4-hydrogen": {
        "input": 1.50,
        "output": 7.50,
        "free_tier": True,
        "source": "https://aistudio.google.com/docs/pricing",
        "checked": "2026-11-22",
        "note": "Free tier is rate limited. Paid rate is flat across the 1M context.",
    },
    "gemini-4-neon": {
        "input": 3.00,
        "output": 15.00,
        "free_tier": False,
        "source": "https://ai.google.dev/gemini-api/docs/pricing",
        "checked": "2026-12-05",
        "note": "No free tier. Instructor comparison in Lab 5 only.",
    },
    "gemini-4-argon": {
        "input": 4.00,
        "output": 20.00,
        "free_tier": False,
        "source": "https://ai.google.dev/gemini-api/docs/pricing",
        "checked": "2026-11-22",
        "note": "$2 input and $10 output through 2026-11-30. $4 and $20 from 2026-12-01.",
    },
    "gemini-4-carbon": {
        "input": 4.00,
        "output": 20.00,
        "free_tier": False,
        "source": "https://aistudio.google.com/docs/pricing",
        "checked": "2026-11-22",
        "note": "Same listed rate as Argon. No free tier. Optional reviewer, not the room default.",
    },
    "gemini-3.8-flash": {
        "input": 0.75,
        "output": 3.75,
        "free_tier": True,
        "source": "https://ai.google.dev/gemini-api/docs/pricing",
        "checked": "2026-11-22",
        "note": "Free-tier reviewer. Introductory paid rate through 2026-12-31.",
    },
    "gemini-3.5-flash-lite": {
        "input": 0.30,
        "output": 2.50,
        "free_tier": True,
        "source": "https://ai.google.dev/gemini-api/docs/pricing",
        "checked": "2026-11-22",
        "note": "Free-tier fixer if Hydrogen quota runs out.",
    },
}

FALLBACK_MODELS = {
    "fixer": ("FIXER_MODEL", _ROLES["fixer"][1]),
    "reviewer": ("REVIEWER_MODEL", _ROLES["reviewer"][1]),
}


def workshop_tier() -> str:
    """Return ``free``, ``paid``, or ``mock``."""
    if os.environ.get("WORKSHOP_MODE", "").strip().lower() == "mock":
        return "mock"
    tier = os.environ.get("WORKSHOP_TIER", "free").strip().lower() or "free"
    if tier not in {"free", "paid", "mock"}:
        raise ValueError("WORKSHOP_TIER must be free, paid, or mock")
    return tier


def resolve_model(role: str) -> str:
    """Return the model id for ``role``.

    An explicit ``FIXER_MODEL`` or ``REVIEWER_MODEL`` wins. Otherwise ``free``
    (the default) uses Hydrogen and Gemini 3.8 Flash. ``paid`` uses Hydrogen
    and Argon. ``mock`` returns the free-tier ids and does not call a model.
    """
    try:
        env_name, free_model, paid_model = _ROLES[role]
    except KeyError as exc:
        known = ", ".join(sorted(_ROLES))
        raise KeyError(f"unknown model role {role!r}; expected one of: {known}") from exc
    raw = os.environ.get(env_name, "").strip()
    if raw:
        model_id = raw
    elif workshop_tier() == "paid":
        model_id = paid_model
    else:
        model_id = free_model
    if not _MODEL_ID.fullmatch(model_id):
        raise ValueError(f"{env_name} must be a single model id token")
    return model_id


def estimate_cost_usd(model_id: str, prompt_tokens: int, output_tokens: int) -> float:
    """Estimate paid-tier cost from the checked price table."""
    if prompt_tokens < 0 or output_tokens < 0:
        raise ValueError("token counts must be zero or positive")
    try:
        prices = TOKEN_PRICES_USD_PER_MILLION[model_id]
    except KeyError as exc:
        known = ", ".join(sorted(TOKEN_PRICES_USD_PER_MILLION))
        raise KeyError(f"no price for {model_id!r}; known models: {known}") from exc
    input_rate = float(prices["input"])
    output_rate = float(prices["output"])
    return (prompt_tokens * input_rate + output_tokens * output_rate) / 1_000_000
