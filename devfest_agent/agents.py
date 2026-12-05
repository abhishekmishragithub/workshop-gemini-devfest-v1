"""ADK agents. Constructing them does not call Gemini."""

from __future__ import annotations

from google.adk import Agent
from pydantic import BaseModel, Field

from devfest_agent.models import resolve_model
from devfest_agent.tools import (
    list_project_files,
    read_project_file,
    run_project_tests,
    stage_patch,
)

FIXER_INSTRUCTION = """
You repair the small ledgerkit project whose tests are failing.
The tools work on a sandbox copy. You cannot touch the original project.
Each model call costs time and quota, so batch tool calls when you can.

Work in this order:
1. Call run_project_tests once.
2. Read starter/README.md rules if needed, then read every module named in the failures.
   You may call read_project_file several times in one turn.
3. Call stage_patch once per file you fix, with the complete new source of that file.
   You may stage several files in one turn.
4. Call run_project_tests again.
5. Stop when the tests pass. Reply with one line per file: what was wrong.

Never edit tests. Do not add network calls, subprocess, eval, exec, or file deletion.
Fix the rule, not the examples: the tests you see are not the only tests that will run.
If stage_patch reports a rejection, read the reason and send a smaller fix.
""".strip()

REVIEWER_INSTRUCTION = """
You review a unified diff for a Python billing library used in a workshop.
The message contains the file path and the diff.
Reply with a JSON object and no other text:
{"approved": true, "reason": "why"}
or
{"approved": false, "reason": "why"}

Approve only a small bugfix under ledgerkit that matches the stated business rules.
Reject edits that change tests, add shell or network access, or use eval or exec.
""".strip()


class ReviewVerdict(BaseModel):
    """Structured reviewer output. ADK asks the model for this shape."""

    approved: bool = Field(description="True only when the diff should be applied.")
    reason: str = Field(description="One or two sentences.")


def build_fixer_agent(model=None) -> Agent:
    """Fast model. Tools are the only way it can read, test, or stage a patch."""
    return Agent(
        name="test_fixer",
        model=model or resolve_model("fixer"),
        description="Reads a small Python project, runs pytest, and stages reviewed patches.",
        instruction=FIXER_INSTRUCTION,
        tools=[list_project_files, read_project_file, run_project_tests, stage_patch],
    )


def build_reviewer_agent(model=None) -> Agent:
    """Second model. It returns a verdict and has no tools at all."""
    return Agent(
        name="diff_reviewer",
        model=model or resolve_model("reviewer"),
        description="Approves or rejects a unified diff before the fixer can keep it.",
        instruction=REVIEWER_INSTRUCTION,
        output_schema=ReviewVerdict,
    )
