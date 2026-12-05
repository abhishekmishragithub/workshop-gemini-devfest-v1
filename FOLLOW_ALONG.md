# Follow along

The whole workshop, step by step. In the room we do Labs 0 to 3 together, and Labs 4 to 6 are demos. Everything here also works at home, with or without a key.

Two rules:

* **Nobody waits.** Behind? Run the same command with `SOLUTION=1`. It uses the reference answer in `workshop/solution.py`, and your own `student.py` stays as it is.
* **No key, no quota, no Wi-Fi?** Add `MOCK=1`. The model becomes a script, everything else stays real (tools, guard, policy, sandbox, verifier), and every line says `scripted`.

No `make` (Windows)? Every `make labN` is `uv run python -m workshop labN`. Add `--solution` or `--mock`.

The only file you edit is `workshop/student.py`. It has three TODOs.

## Lab 0. Get ready (2 minutes)

```bash
git clone https://github.com/abhishekmishragithub/workshop-gemini-devfest-v1.git
cd workshop-gemini-devfest-v1
uv sync --locked
cp .env.example .env
make check
```

You want `DOCTOR_OK`. The line `starter tests fail, as they should` is correct: that is the bug you will fix.

Add a free key from https://aistudio.google.com/apikey to `.env` as `GEMINI_API_KEY=...`, then:

```bash
make live
```

You want `LIVE_OK`.

| You see | Do |
| --- | --- |
| `DOCTOR_OK` and `LIVE_OK` | Ready. |
| `DOCTOR_OK`, no key | Fine. Every lab runs on the scripted model. |
| 429 at `make live` | `export FIXER_MODEL=gemini-3.5-flash-lite` and keep it for the session. |
| No `DOCTOR_OK` | `uv sync --locked` again. Still red: use Cloud Shell (https://shell.cloud.google.com), same commands. |

## Lab 1. The raw loop, write `dispatch()` (9 minutes)

**Edit:** `workshop/student.py`, TODO 1, function `dispatch(tools, name, args)`.

**Goal:** this function is the only door between what the model asks for and what runs on your machine.

1. Look up `name` in `tools`.
2. Not there: return `{"ok": False, "error": f"unknown tool: {name}"}`. Do not raise.
3. Call it with `**args`. If that raises `TypeError` (wrong arguments), return `{"ok": False, "error": ...}`.
4. Otherwise return the tool's result.

<details><summary>Stuck? Paste this into TODO 1</summary>

```python
def dispatch(tools, name, args):
    tool = tools.get(name)
    if tool is None:
        return {"ok": False, "error": f"unknown tool: {name}"}
    try:
        return tool(**(args or {}))
    except TypeError as exc:
        return {"ok": False, "error": f"bad arguments for {name}: {exc}"}
```

</details>

```bash
make lab1
```

**Expect:**

```text
  ok  unknown tool is refused
  ok  bad arguments are refused
model call 1: run_project_tests() -> passed=False ...
...
== Diagnosis ==
(one line per root cause: money.py, tax.py, invoice.py)
LAB1_OK
```

In the scripted run the model also asks for `open_browser`, and your `dispatch` refuses it.

**Read after:** `devfest_agent/raw_loop.py`. The loop is about ten lines. Automatic function calling is off, so the model only proposes.

**Catch up:** `make lab1 SOLUTION=1`. **No quota:** `make lab1 MOCK=1`.

## Lab 2. The ADK fixer, write `build_fixer()` (9 minutes)

**Edit:** `workshop/student.py`, TODO 2, function `build_fixer(model, catalog, instruction)`.

Return an ADK agent with exactly four tools from `catalog`:

```python
from google.adk import Agent
return Agent(
    name="test_fixer",
    model=model,
    instruction=instruction,
    tools=[catalog[n] for n in ("list_project_files", "read_project_file",
                                "run_project_tests", "stage_patch")],
)
```

**Try this first:** add `catalog["run_shell"]` to the list and run `make lab2 MOCK=1`. You get `REFUSED: the fixer was given run_shell`. The harness checks the agent before it runs. Take it out again.

```bash
make lab2
```

**Expect:** the agent runs the tests (6 failed), reads three files in one turn, stages three patches (`stage_patch: written`), reruns the tests (6 passed). Then:

```text
  model calls: 5  tokens: ...  seconds: ~30
  public tests  : PASS 6 passed
  run folder    : runs/<id>-lab2  (trace.jsonl, patch.diff, result.json)
Visible tests are green. Is it fixed? Lab 3 decides.
LAB2_OK
```

A red run is a result, not a crash. Read `runs/<id>-lab2/trace.jsonl`. Lab 3 works on any run.

**Catch up:** `make lab2 SOLUTION=1`. **No quota:** `make lab2 MOCK=1`, or `export FIXER_MODEL=gemini-3.5-flash-lite`.

## Lab 3. The verification gate, write `verdict()` (10 minutes)

**First, run it unchanged:**

```bash
make lab3
```

The starter gate only trusts the public tests. It approves a shortcut fix and prints a red line saying so. That is what most agent demos ship.

**Edit:** `workshop/student.py`, TODO 3, function `verdict(evidence)`. The evidence comes from `devfest_agent/verify.py` and the model never sees it.

Return `(True, "verified")` only when all of these hold. Otherwise return `(False, "<first reason>")`.

1. `evidence["baseline"]["passed"]` is False. The original really failed.
2. `evidence["changed_files"]` is not empty.
3. Every changed file starts with `ledgerkit/`. No test edits.
4. `evidence["public"]["passed"]` is True.
5. `evidence["hidden"]["passed"]` is True. The held-out tests the agent never saw.

<details><summary>Stuck? Paste this into TODO 3</summary>

```python
def verdict(evidence):
    if evidence["baseline"]["passed"]:
        return False, "baseline already passes, so there was no failure to fix"
    changed = evidence["changed_files"]
    if not changed:
        return False, "no files changed"
    outside = [p for p in changed if not p.startswith("ledgerkit/")]
    if outside:
        return False, f"changed files outside ledgerkit: {', '.join(outside)}"
    if not evidence["public"]["passed"]:
        return False, "public tests still fail"
    if not evidence["hidden"]["passed"]:
        return False, "held-out tests fail, so the fix only fits the visible examples"
    return True, "verified"
```

</details>

```bash
make lab3
```

**Expect:**

```text
  your gate says: REJECTED (held-out tests fail, ...)
  ok  reference fix                    want approve got approve
  ok  shortcut: visible tests only     want reject  got reject
  ... six cases ...
  6/6 cases
== Lab 3, step 3. Your own Lab 2 run ==
  verdict: VERIFIED (verified)
LAB3_OK
```

**Catch up:** `make lab3 SOLUTION=1`.

This is where the session's main idea lives: the model that wrote the fix never grades the fix.

---

The room stops coding here. Labs 4 to 6 were demos. Run them whenever you like.

## Lab 4. A reviewer agent over A2A (run later, 3 minutes)

Nothing to write.

```bash
make lab4
```

It starts a second agent (`diff_reviewer`, `gemini-3.8-flash`) as its own A2A server on 127.0.0.1 with a random bearer token, then:

```text
  agent card, no token : 401
  agent card, token    : 200  name=diff_reviewer
  verdict: APPROVED ...        (your Lab 2 diff)
  verdict: REJECTED ...        (a diff that edits a test)
LAB4_OK
```

The reviewer is a second opinion. It can be wrong. The Lab 3 gate still decides.

**No quota:** `make lab4 MOCK=1`. **Read:** `devfest_agent/a2a_server.py`, `devfest_agent/auth.py`.

## Lab 5. Evals (run later, 2 to 5 minutes)

Lab 5 needs TODO 3 done, or `SOLUTION=1`.

Start with the scripted pair. It is the clearest table:

```bash
make lab5 MOCK=1
```

Both scripted models get the public tests green every time. Only one is ever verified.

Then live, with your key:

```bash
make lab5 RUNS=3 MODELS=gemini-4-hydrogen,gemini-3.5-flash-lite
```

**Expect:** a table with public green, verified, calls per run, tokens, $ per run, $ per verified fix and p50 seconds, then `LAB5_OK`. Results are saved under `runs/eval-*.json`.

Our numbers on this fixture: Hydrogen verified 3/3 at about $0.063 per verified fix. Flash-Lite went green 2/3 and verified 1/3. Neon verified 3/3 at about $0.165. Costs are list-price estimates from `devfest_agent/models.py`.

## Lab 6. Deploy it privately (run later, optional)

Lab 6 runs in Cloud Shell (https://shell.cloud.google.com), which already has `gcloud`. Pick a lane.

### Lane A: workshop project (you joined the group)

You need the Google account that joined https://groups.google.com/g/gemini-worskhop. No card, no key: the service reaches Gemini through Vertex AI with its own identity. The workshop project stays up for a short while after the session.

```bash
git clone https://github.com/abhishekmishragithub/workshop-gemini-devfest-v1.git
cd workshop-gemini-devfest-v1
export GOOGLE_CLOUD_PROJECT=devfest-blr-2027
make deploy                           # about 30 s
```

### Lane B: your own project (no group)

You need a Google Cloud project with billing linked (a free trial works) and your AI Studio key. At DevFest you can also claim the event credit at https://g.dev/credits/promo-68df5a616b8cf876. It creates a new project with temporary billing (it ends 12 hours after you claim). Use that project ID below. The service is built from this folder and your key goes into Secret Manager. Only the service's own account can read it. The key is never in the image or in a plain environment variable.

```bash
git clone https://github.com/abhishekmishragithub/workshop-gemini-devfest-v1.git
cd workshop-gemini-devfest-v1
export GOOGLE_CLOUD_PROJECT=<your project id>
export GEMINI_API_KEY=<your key>      # or put it in .env
make deploy-own                       # enables APIs, stores the key, builds, deploys: 3 to 5 min
```

Do not paste your key on a shared screen.

### Then, in either lane

```bash
make cloud-private     # no token: HTTP 403, LAB6_PRIVATE_OK
make cloud-call        # your token: Gemini repairs ledgerkit in the cloud, verified True, LAB6_OK
make cloud-shortcut    # the scripted shortcut: verified False, held-out tests fail
make cloud-logs        # the last log lines
```

`make cloud-call` takes about 30 seconds to 2 minutes. If it prints `LAB6_FAILED`, the service answered but could not use Gemini. Read the `error` line (429 means quota).

### How the cloud service reaches Gemini

Same code in every lane. Only the settings below change.

```mermaid
flowchart LR
  you["You in Cloud Shell<br/>(your Google identity)"] -->|"make cloud-call<br/>identity token"| run["Cloud Run: fixer-you<br/>private, runs as fixer-runtime"]
  run -->|"Lane A: Vertex AI,<br/>service account identity, no key"| vertex["Gemini on Vertex AI"]
  sm["Secret Manager<br/>gemini-api-key"] -.->|"Lane B: mounted as GEMINI_API_KEY,<br/>only fixer-runtime can read it"| run
  run -->|"Lane B: API key"| api["Gemini API<br/>(your AI Studio key)"]
```

| Where | How it gets Gemini | Set in |
| --- | --- | --- |
| Your laptop (Labs 1 to 5) | `GEMINI_API_KEY` in `.env`, which is gitignored | `.env` |
| Lane A, workshop project | `GOOGLE_GENAI_USE_VERTEXAI=TRUE`. The service calls Vertex AI as its own service account. There is no key anywhere. Your group membership lets you deploy and call. | `cloud/deploy.sh` |
| Lane B, your own project | Step 3 copies your key into Secret Manager as `gemini-api-key` and lets only `fixer-runtime` read it. Step 4 deploys with `--set-secrets GEMINI_API_KEY=gemini-api-key:latest`, so Cloud Run mounts it when the service starts. | `cloud/deploy_own.sh` |

The google-genai client picks the path from those environment variables. The agent, tools, guard and verifier are the same code in all three.

**What makes it production-shaped** (`cloud/deploy.sh`, `cloud/deploy_own.sh`):

* `--no-allow-unauthenticated`: no identity token, no call.
* `--service-account`: the service runs as its own account with one narrow permission.
* `--max-instances 1 --concurrency 1 --timeout 300`: a ceiling on spend.
* No key in the workshop lane. A secret, not a variable, in your own lane.

**Clean up (lane B):**

```bash
gcloud run services delete fixer-<your handle> --region asia-south1 --project $GOOGLE_CLOUD_PROJECT
```

## Homework

Change the harness, not the model. Keep the model and the fixture fixed. Change one thing:

* a sharper instruction (give it the rules from `starter/README.md` first)
* a better tool (make `run_project_tests` return only the failing asserts)
* a fallback model (retry on Flash-Lite after a 429, and count it)

Run `make lab5` before and after with the same `RUNS`. If the verified rate goes up or the cost per verified fix goes down, you did harness engineering. Ideas for bigger projects are in [docs/production.md](docs/production.md#future-scope).

## Where to read more

* [docs/production.md](docs/production.md): what changes for real repositories.
* [SECURITY.md](SECURITY.md): what the agent can and cannot do.
