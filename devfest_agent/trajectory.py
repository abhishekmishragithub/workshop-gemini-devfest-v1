"""Offline mirror of ADK ``tool_trajectory_avg_score`` match type EXACT.

``adk eval`` scores the live agent. This helper lets the workshop tests check
tool names and arguments without a model call. A case scores 1.0 only when
the actual calls equal the expected calls in order, including arguments.
"""

from __future__ import annotations

from typing import Any


def exact_tool_score(
    actual: list[dict[str, Any]],
    expected: list[dict[str, Any]],
) -> float:
    """Return 1.0 for an exact name-and-args match, otherwise 0.0."""
    if len(actual) != len(expected):
        return 0.0
    for got, want in zip(actual, expected, strict=True):
        if got.get("name") != want.get("name"):
            return 0.0
        if got.get("args") != want.get("args"):
            return 0.0
    return 1.0


def average_score(scores: list[float]) -> float:
    if not scores:
        return 0.0
    return sum(scores) / len(scores)
