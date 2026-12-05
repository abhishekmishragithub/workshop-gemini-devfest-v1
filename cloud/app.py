"""The fixer as a private Cloud Run service.

POST /repair runs one bounded repair of the bundled ledgerkit copy, then the
same independent verification as Lab 3, and returns the evidence.

It never takes code or a repository from the caller. It only repairs the
fixture baked into the image, one request at a time.
"""

from __future__ import annotations

import asyncio
import os

from devfest_agent.repair import repair_once
from devfest_agent.runtime import backend_label, fixer_model_name, load_env
from fastapi import FastAPI
from pydantic import BaseModel
from workshop import solution

load_env()
app = FastAPI(title="DevFest Bengaluru test fixer", docs_url=None, redoc_url=None)
_one_at_a_time = asyncio.Lock()


class RepairRequest(BaseModel):
    persona: str | None = None  # "scripted-shortcut" shows a rejected fix without a model call


@app.get("/healthz")
def healthz() -> dict:
    return {
        "ok": True,
        "service": os.environ.get("K_SERVICE", "local"),
        "backend": backend_label(),
        "model": fixer_model_name(),
    }


@app.post("/repair")
async def repair(request: RepairRequest | None = None) -> dict:
    model = fixer_model_name()
    if request and request.persona in {"scripted-honest", "scripted-shortcut"}:
        model = request.persona
    async with _one_at_a_time:
        run = await repair_once(solution.build_fixer, model, label="cloud")
    approved, reason = solution.verdict(run.evidence)
    evidence = run.evidence
    return {
        "service": os.environ.get("K_SERVICE", "local"),
        "model": model,
        "verified": approved,
        "reason": reason,
        "public_tests": evidence["public"]["summary"],
        "held_out_tests": evidence["hidden"]["summary"],
        "changed_files": evidence["changed_files"],
        "model_calls": run.llm_calls,
        "tokens": run.prompt_tokens + run.output_tokens,
        "seconds": run.seconds,
        "error": run.error,
        "diff": evidence["diff"],
    }
