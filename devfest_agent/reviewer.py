"""Reviewer decisions. The repair loop treats ``approved`` as data, never as code."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Protocol

from devfest_agent.policy import scan_python


@dataclass(frozen=True)
class ReviewDecision:
    """A reviewer's yes or no, plus a short reason."""

    approved: bool
    reason: str
    reviewer: str


class Reviewer(Protocol):
    """Something that can approve or reject a diff."""

    def review(self, *, path: str, diff: str, new_content: str) -> ReviewDecision:
        """Return a decision. Implementations must not execute ``new_content``."""


class LocalPolicyReviewer:
    """Offline reviewer used by the self-check and unit tests.

    It approves only when the static policy passes and the diff is non-empty.
    It does not call a model. The live workshop path uses ``A2AReviewer`` instead.
    """

    name = "local-policy"

    def __init__(self) -> None:
        self.calls = 0

    def review(self, *, path: str, diff: str, new_content: str) -> ReviewDecision:
        self.calls += 1
        allowed, reason = scan_python(new_content)
        if not allowed:
            return ReviewDecision(False, reason, self.name)
        if not diff.strip():
            return ReviewDecision(False, "empty diff", self.name)
        if not path.startswith("ledgerkit/") or not path.endswith(".py"):
            return ReviewDecision(False, "path is outside ledgerkit", self.name)
        return ReviewDecision(True, "policy passed and the diff is non-empty", self.name)


class FixedDecisionReviewer:
    """Test double that returns one fixed decision and counts calls."""

    def __init__(self, approved: bool, reason: str = "fixed decision") -> None:
        self.approved = approved
        self.reason = reason
        self.calls = 0

    def review(self, *, path: str, diff: str, new_content: str) -> ReviewDecision:
        del path, diff, new_content
        self.calls += 1
        return ReviewDecision(self.approved, self.reason, "fixed")


def parse_review_decision(text: str, *, reviewer: str) -> ReviewDecision:
    """Parse a JSON object from reviewer text. This never uses ``eval``."""
    blob = _first_json_object(text)
    if blob is None:
        return ReviewDecision(False, "reviewer response was not a JSON object", reviewer)
    try:
        payload = json.loads(blob)
    except json.JSONDecodeError:
        return ReviewDecision(False, "reviewer JSON could not be parsed", reviewer)
    if not isinstance(payload, dict):
        return ReviewDecision(False, "reviewer JSON must be an object", reviewer)
    approved = payload.get("approved")
    reason = payload.get("reason")
    if not isinstance(approved, bool) or not isinstance(reason, str) or not reason.strip():
        return ReviewDecision(False, "reviewer JSON must include bool approved and string reason", reviewer)
    if len(reason) > 500:
        reason = reason[:500]
    return ReviewDecision(approved, reason.strip(), reviewer)


def _first_json_object(text: str) -> str | None:
    start = text.find("{")
    if start < 0:
        return None
    decoder = json.JSONDecoder()
    try:
        _, end = decoder.raw_decode(text[start:])
    except json.JSONDecodeError:
        return None
    return text[start : start + end]
