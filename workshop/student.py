"""Your file. Three TODOs, one per lab. Everything else is already wired.

Stuck or behind? Every lab takes --solution, which uses workshop/solution.py
instead of this file. Nobody waits for anybody.
"""

from __future__ import annotations

from collections.abc import Callable


# ---------------------------------------------------------------------------
# TODO 1 (Lab 1, the raw loop)
#
# Gemini answered with a function call: a tool name and a dict of arguments.
# The model does not run anything. Your code does.
#
# Look up `name` in `tools`. If it is not there, return
#     {"ok": False, "error": f"unknown tool: {name}"}
# instead of raising. If the arguments do not fit the function (TypeError),
# return {"ok": False, "error": ...} as well. Otherwise call it and return
# its result.
#
# Why it matters: this function is the only door between model output and
# your machine. An unknown name must never fall through to anything else.
# ---------------------------------------------------------------------------
def dispatch(tools: dict[str, Callable[..., dict]], name: str, args: dict) -> dict:
    raise NotImplementedError("TODO 1: look up the tool, refuse unknown names, call it")


# ---------------------------------------------------------------------------
# TODO 2 (Lab 2, the ADK agent)
#
# Build the fixer with google.adk.Agent:
#     from google.adk import Agent
#     Agent(name="test_fixer", model=model, instruction=instruction, tools=[...])
#
# `catalog` holds every tool the harness can offer. Pick only what a test
# fixer needs: list_project_files, read_project_file, run_project_tests and
# stage_patch. The catalog also has run_shell. Leave it out. Lab 2 refuses
# to start an agent that can open a shell.
# ---------------------------------------------------------------------------
def build_fixer(model, catalog: dict[str, Callable[..., dict]], instruction: str):
    raise NotImplementedError("TODO 2: return an ADK Agent with the four safe tools")


# ---------------------------------------------------------------------------
# TODO 3 (Lab 3, the verification gate)
#
# `evidence` comes from devfest_agent/verify.py. The model never sees it.
#
#   evidence["baseline"]["passed"]  original project passes its tests?
#   evidence["changed_files"]       list of relative paths the fix changed
#   evidence["public"]["passed"]    candidate passes the tests the agent saw?
#   evidence["hidden"]["passed"]    candidate passes held-out tests?
#
# Return (True, "verified") only when ALL of these hold:
#   * the baseline failed (otherwise there was no bug to fix)
#   * at least one file changed
#   * every changed file is under ledgerkit/ (tests were not touched)
#   * public tests pass
#   * held-out tests pass
# Otherwise return (False, "<the first reason it failed>").
#
# The line below is what most agent demos ship: trust the visible tests.
# Run `make lab3` once before you change it, and watch what it lets through.
# ---------------------------------------------------------------------------
def verdict(evidence: dict) -> tuple[bool, str]:
    return evidence["public"]["passed"], "public tests pass"
