# FAQ

Questions people ask about this workshop, with short answers.

## Concepts

**Why an agent at all? Why not a script?**
Diagnosing a failure has a variable path: which file to read, what the rule means, which fix is smallest. That part benefits from a model. Everything around it is deterministic and should stay code: checkout, budgets, test runs, verification, approval. If you already know the failure class, write a script.

**What exactly is the harness?**
Everything except the model: the tool list, the path guard, the static policy, the sandbox, the call and iteration budgets, the trace, and the verifier. ADK gives you the generic loop. The harness is your contract for this task.

**Can the model cheat?**
Yes. It can fit the visible examples (the shortcut in Lab 3), edit tests, or special-case inputs. Held-out tests and a gate outside the model catch the first two. Nothing finite proves correctness for every input, so production adds human review.

**Is the reviewer agent enough?**
No. It is a second model's opinion. It can approve a wrong fix or reject a right one. It is useful as an early filter in `stage_patch`. The decision belongs to executable evidence.

**A2A vs MCP vs ADK?**
ADK builds and runs agents. MCP connects an agent to tools and data. A2A connects one agent to another agent it does not control. All three need authentication and authorisation on top.

**Why are evals different from unit tests?**
Unit tests check deterministic code. Agent runs are stochastic, so you sample: same fixture, same settings, several runs, then a rate. Count the failures, not only the wins.

**Why not use Antigravity instead of ADK?**
Antigravity (CLI, IDE, SDK) is a ready agent runtime with its own tools, policies, and hooks. It is a fine way to reuse a runtime. It still does not know what a correct patch is for your repo, so you keep the independent tests, the gate, and the publish policy. The SDK is pre-1.0 and was not stable enough to make it a workshop dependency.

## Models and memory

**Why Hydrogen?**
It has a free tier, so the whole room runs it on a free key, and it verified 3 of 3 in our runs at about $0.063 per verified fix.

**Why not Neon?**
We measured it. Neon verified 3 of 3, the same as Hydrogen, at about $0.165 per verified fix and 67 seconds median against 28. It has no free tier. More model was not more proof, and the gate decides either way.

**Why Flash in the cloud demo?**
The workshop project's billing was just upgraded. Until Google's account review finishes, Hydrogen on Vertex AI in that project returns 429, so the cloud lane uses `gemini-3.8-flash`. Same harness, same verifier, verified fix. `make deploy-own` in your own project uses Hydrogen with your key.

**Why not the cheapest model, Flash-Lite?**
Cost per verified fix, not per run. Flash-Lite went green twice and was right once in three runs.

**Does the agent have memory?**
Not between runs, on purpose. Each run starts a fresh ADK session, which keeps runs reproducible and evals comparable. To add memory, store only verified and merged fixes, retrieve similar ones for a new failure, and keep it only if `make lab5` improves. See [production.md](production.md#future-scope).

## Safety

**Is the sandbox secure?**
It is a teaching sandbox. Pytest runs in a copied tree, from a fixed argument list, without a shell, with network calls blocked and secrets removed from the environment. On Linux it also uses a network namespace when allowed. It is not an adversarial boundary. Production uses disposable workers (containers or microVMs) with no credentials and no network.

**What stops the agent writing outside `ledgerkit/`?**
`PathGuard` resolves every path, refuses `..`, absolute paths, hidden files and symlinks, and only allows writes to existing `ledgerkit/*.py` files. The static policy refuses imports like `subprocess` and calls like `eval` before the reviewer is asked.

**What happens at the budget limit?**
It fails closed. The run stops, the trace and evidence are kept, and nothing is applied. In production that becomes an escalation to a human.

**Is the Cloud Run service safe to leave up?**
It repairs only the fixture baked into the image, takes no code from callers, needs an identity token, runs one request at a time on one instance, and its service account can call Vertex AI and write logs, nothing else. Still, tear it down after the session.

## Practical

**Do I need a paid subscription?**
No. The labs need a free AI Studio API key, or nothing at all (scripted model). A Gemini app subscription (Google AI Pro) does not give API access to the agents you build here.

**I don't want to join the Google group. Can I still deploy?**
Yes. Use your own project with billing (a free trial works): `export GOOGLE_CLOUD_PROJECT=<yours>`, `export GEMINI_API_KEY=<key>`, `make deploy-own`. It keeps the key in Secret Manager and builds in 3 to 5 minutes. See [FOLLOW_ALONG.md](../FOLLOW_ALONG.md#lab-6-deploy-it-privately-run-later-optional).

**Hydrogen returns 429.**
The free tier is rate limited per project. `export FIXER_MODEL=gemini-3.5-flash-lite` or add `MOCK=1`. The harness retries 429 with backoff first.

**Can I use this at work tomorrow?**
Start in shadow mode: run it on past CI failures, compare its patches to what humans merged, and measure verified rate and cost. Then draft PRs only, with CODEOWNERS review and protected checks. Never auto-merge. See [production.md](production.md).

**Can I point it at my own repo?**
Not as is. Paths, tests and policy are written for `ledgerkit`. Read [SECURITY.md](../SECURITY.md) first, then change `PathGuard.WRITE_PREFIX`, the fixture, and the held-out tests.

## Troubleshooting

| Symptom | Fix |
| --- | --- |
| `starter tests passed` | `git checkout -- starter` |
| `uv` not found | Install uv and open a new terminal, or use Cloud Shell |
| Versions do not match pins | `uv sync --locked`. Do not upgrade `google-genai` to 3.x, ADK 2.15 rejects it |
| `TODO n is not done yet` | Finish it, or rerun with `SOLUTION=1` |
| 401, 403 from Gemini | Key in `.env` as `GEMINI_API_KEY`, then `make live` |
| 404 model | That key's project cannot see the model. Try `gemini-3.5-flash-lite` |
| Lab 4 reviewer does not start | A port clash or an old process. Rerun, it picks a free port |
| `make deploy` permission denied | Your Google account is not in the workshop group yet. Or use `make deploy-own` in your own project |
| `LAB6_FAILED` | The service answered but could not use Gemini. Read the `error` line: 429 is quota, 403 "eligible paid billing account" means a free-trial project, so use `make deploy-own` |
| `make cloud-call` returns 500 | `make cloud-logs` and read the last error |
