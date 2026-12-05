# From workshop to production

The workshop builds the inner repair loop and runs it locally and on Cloud Run. This page is what changes when the input is a real repository and a real CI failure.

## The target architecture

```text
developer pushes
      |
CI fails  ------------------>  authenticated webhook (repo, SHA, job id)
                                       |
                              queue, idempotency key = repo + SHA + job
                                       |
                 +---------------------v----------------------+
                 |  disposable repair worker, no credentials  |
                 |  1. reproduce the failure at the pinned SHA |
                 |  2. Gemini investigates and stages patches  |
                 |  3. budgets: calls, tokens, wall clock      |
                 +---------------------+----------------------+
                                       |
                     independent verifier (separate job, separate identity)
                     public tests + held-out or protected tests + policy
                          |                              |
                    verification fails            verified candidate
                          |                              |
                  escalate to an engineer         reviewer agent + CODEOWNERS
                  with trace and evidence                |
                                                    draft PR
                                                         |
                                                  human approval
```

## When to use it

| Good first candidates | Avoid at first |
| --- | --- |
| Deterministic unit-test regressions | Flaky or infrastructure failures |
| Dependency bumps that break an SDK | Security-critical code paths |
| API compatibility breaks | Database migrations |
| Repetitive CI failures in libraries | Ambiguous business rules |
| Open-source maintenance chores | Large refactors |
| Repos with strong tests | Repos with weak or missing tests |

If a deterministic script can fix the class of failure, use the script.

## Practices

| Area | Practice |
| --- | --- |
| Execution | Ephemeral, isolated workers. No network unless allowlisted. No host credentials inside the sandbox. |
| Permissions | Narrow tools, least-privilege service accounts, short-lived credentials. |
| Context | Treat code, CI logs and tool output as untrusted input. They can carry prompt injection. |
| Reliability | Bounded retries, deadlines, explicit failure states. Fail closed. |
| Verification | A separate job with its own identity runs protected tests the agent cannot read or edit. |
| Cost | Token and call budgets per run, concurrency caps, budget alerts, a kill switch. |
| Observability | Structured traces of every tool call, token counts, latency, verdicts. Keep them. |
| Evaluation | A fixed set of past failures, rerun on every prompt, tool or model change. Track verified rate and cost per verified fix. |
| Delivery | Draft PRs only. Branch protection, CODEOWNERS, required checks. Never auto-merge. |
| Operations | Shadow mode first. Measure false fixes. Roll out repo by repo. |

## Rollout

1. **Shadow.** Run on historical failures. No writes. Compare with the human fix.
2. **Draft PRs.** Allowlisted repos only. Evidence and trace attached to the PR.
3. **Scale.** Queue, retries, per-repo quotas, dashboards, incident playbook.

## What the workshop code does not do

* It repairs one fixture, not arbitrary repositories.
* The local sandbox is a teaching sandbox, not an adversarial boundary.
* The Cloud Run service runs model-written code for that fixture inside the service container. For real repositories, run tests in a separate execution plane, for example Cloud Run jobs or GKE Sandbox, with no credentials.
* There is no webhook, queue or PR integration.

## Future scope

What to build next on this repo. Each one is a weekend project. The rule stays the same: the verifier stays outside the model, everything else can grow. Measure every change with `make lab5`, same model, same `RUNS`, before and after.

| Area | Build | How to tell it helped |
| --- | --- | --- |
| Memory | After a fix is verified and merged, store the failure signature, the accepted diff and the verdict. On a new failure, retrieve similar past fixes as context or through a read-only `search_past_fixes` tool. ADK has pluggable memory services in `google.adk.memory`. Store only verified, merged fixes. | Verified rate up or calls per run down, with memory on vs off. Watch for stale or poisoned entries. |
| Real repos | Run each attempt in a disposable container (Cloud Run jobs, GKE Sandbox) with no network and no secrets. Add search and read-range tools, accept diffs instead of full files, make the write prefix and test command per-repo config. | The same eval set still verifies, on a repo bigger than one file per module. |
| Delivery | CI goes red, a webhook queues the job, the worker proposes, the verifier checks, a GitHub App opens a draft PR with the diff, trace and evidence. A human merges. | Time from red CI to a reviewable draft PR. False-fix rate in review. |
| Evals | Every real failure becomes a fixture with its own held-out tests. Rerun the set on every prompt, tool or model change, in CI. | A trend line of verified rate and cost per verified fix per change. |
| Budgets | Track cost per verified fix per repo. Stop a run that costs more than a human fix. Per-repo quotas and a kill switch. | Spend per verified fix stays flat as volume grows. |
| Reviewers | Specialist critics (security, style, test quality) over A2A, each with its own auth. Advice only. The verifier still decides. | Fewer human review comments on verified PRs. |
