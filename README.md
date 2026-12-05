# Build a Gemini Agent That Fixes Failing Tests, Then Prove It Works

Hands-on workshop, DevFest Bengaluru 2026, Saturday 5 December, 2:00 to 3:00 pm. 60 minutes. Intermediate to advanced. Python.

Slides: [slides/prove-it-works.pdf](slides/prove-it-works.pdf). Step by step: [FOLLOW_ALONG.md](FOLLOW_ALONG.md).

Most agent demos stop at "the tests went green". In this one the agent fixes a broken billing library, and then something it cannot see or touch decides whether the fix is real.

```text
agent proposes  ->  harness enforces  ->  verifier decides  ->  ship it, privately
(Gemini + ADK)      (tools, guard,         (held-out tests,     (Cloud Run, Vertex AI,
                     policy, sandbox)       your gate)            no API key)
```

**Before the day:** do [SETUP.md](SETUP.md). It takes 10 minutes and ends with `DOCTOR_OK`.

**On the day and after:** [FOLLOW_ALONG.md](FOLLOW_ALONG.md) walks you through every lab, step by step.

## What you build

| Lab | You write | What it teaches |
| --- | --- | --- |
| 1. Raw loop | `dispatch()`, 6 lines | What every agent framework does under the hood. The model only proposes calls. Your code decides what runs. |
| 2. ADK fixer | `build_fixer()`, 8 lines | An ADK agent with four narrow tools. No shell. It repairs a sandbox copy. |
| 3. Verification gate | `verdict()`, 12 lines | Green visible tests are not proof. Held-out tests and a gate outside the model are. |
| 4. Reviewer over A2A (demo) | nothing new | A second agent in its own process, bearer-token protected. Advice, not proof. |
| 5. Evals (demo) | nothing new | Verified rate, cost per verified fix, and latency across repeated runs and models. |
| 6. Deploy (demo, optional) | nothing new | A private Cloud Run service with its own identity. Workshop project: Gemini through Vertex AI, no key. Your own project: your key in Secret Manager. |

All three TODOs are in one file: [`workshop/student.py`](workshop/student.py).

## The clock

In the room you code Labs 1 to 3. Labs 4 to 6 are short demos that you run later from [FOLLOW_ALONG.md](FOLLOW_ALONG.md).

| Time | Block |
| --- | --- |
| 2:00 | Opening demo: an agent makes 6 failing tests pass. Would you merge it? |
| 2:06 | Six ideas: model vs harness, the loop, three owners, tools, where it runs at work, when not to use it |
| 2:14 | Lab 0. `make check` and `make live` |
| 2:16 | Lab 1. Raw loop, you write `dispatch()` |
| 2:25 | Lab 2. ADK fixer, you write `build_fixer()` |
| 2:34 | Lab 3. Verification gate, you write `verdict()` |
| 2:44 | Lab 4. Reviewer over A2A (demo) |
| 2:47 | Lab 5. Evals and which model (demo) |
| 2:50 | Lab 6. Deploy to Cloud Run (demo, optional) |
| 2:53 | Production checklist, what's next, homework, Q&A |

## Commands

```bash
make check            # laptop ready? ends with DOCTOR_OK (no key needed)
make live             # one tiny Gemini call, ends with LIVE_OK
make lab1             # ... through make lab5
make lab3 SOLUTION=1  # use the reference answer and keep up
make lab2 MOCK=1      # scripted model: no key, no quota, no Wi-Fi
make lab5 RUNS=2 MODELS=gemini-4-hydrogen,gemini-3.5-flash-lite
```

No `make` (Windows)? Every lab is `uv run python -m workshop lab1` and so on. Add `--solution` or `--mock`.

Lab 6 is optional. It runs in [Cloud Shell](https://shell.cloud.google.com), which already has `gcloud`. Two lanes:

```bash
git clone https://github.com/abhishekmishragithub/workshop-gemini-devfest-v1.git
cd workshop-gemini-devfest-v1

# Lane A: you joined the workshop group. No card, no key.
export GOOGLE_CLOUD_PROJECT=devfest-blr-2027
make deploy           # private service from the workshop image, about 30 s

# Lane B: your own project with billing, and your AI Studio key.
export GOOGLE_CLOUD_PROJECT=<your project>
export GEMINI_API_KEY=<your key>
make deploy-own       # builds from source, key kept in Secret Manager, 3 to 5 min

# Then, either lane:
make cloud-private    # no token: 403
make cloud-call       # your token: Gemini repairs ledgerkit in the cloud, verified True
make cloud-shortcut   # the shortcut fix, rejected by the same verifier
make cloud-logs
```

## Three ways to reach Gemini

| Lane | Setup | Use it when |
| --- | --- | --- |
| AI Studio key | `GEMINI_API_KEY` in `.env` | Default on your laptop. Free tier, rate limited per project. |
| Vertex AI | `GOOGLE_GENAI_USE_VERTEXAI=TRUE`, `GOOGLE_CLOUD_PROJECT`, `GOOGLE_CLOUD_LOCATION=global` | Cloud Run in the workshop project. No key at all. |
| Scripted model | nothing, or `MOCK=1` | No key, no quota, no Wi-Fi. Tools, guard, sandbox, and verifier stay real. Output is labelled `[scripted]`. |

Hit a 429? `export FIXER_MODEL=gemini-3.5-flash-lite` and rerun, or add `MOCK=1`.

## Catch-up rule

Nobody waits. If you are behind, run the same lab with `SOLUTION=1` and keep the room's pace. Your own `student.py` is still there for later.

## Where things are

| Path | What |
| --- | --- |
| `workshop/student.py` | your three TODOs |
| `workshop/solution.py` | reference answers |
| `starter/` | ledgerkit, a GST billing library with 6 failing tests. The agent repairs a copy. |
| `verifier/hidden_tests/` | held-out tests. The agent never sees this folder. |
| `verifier/shortcut/` | a plausible wrong fix that passes the visible tests |
| `devfest_agent/` | the harness: tools, path guard, policy, sandbox, verifier, A2A, scripted model |
| `cloud/` | the Cloud Run app and the deploy scripts |
| `runs/` | every run writes `trace.jsonl`, `patch.diff`, `result.json` here (gitignored) |
| `docs/` | production guide, study guide, FAQ, speaker script, instructor notes |

## Pins

`google-adk` 2.15.0, `a2a-sdk` 1.3.1, `google-genai` 2.34.0, Python 3.11 or newer. Locked in `uv.lock`.

Models: fixer `gemini-4-hydrogen` (free tier exists; paid $1.50 in, $7.50 out per 1M tokens). Reviewer `gemini-3.8-flash`. Quota fallback `gemini-3.5-flash-lite`. Prices in [`devfest_agent/models.py`](devfest_agent/models.py), checked against https://aistudio.google.com/docs/pricing.

Read [SECURITY.md](SECURITY.md) before you point this agent at any repository other than `starter/`. Read [docs/production.md](docs/production.md) before you put anything like it in CI.
