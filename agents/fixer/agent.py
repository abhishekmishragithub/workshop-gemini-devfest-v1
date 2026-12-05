"""Fixer agent entrypoint. ``adk`` imports ``root_agent`` from this module."""

from devfest_agent.agents import build_fixer_agent

root_agent = build_fixer_agent()
