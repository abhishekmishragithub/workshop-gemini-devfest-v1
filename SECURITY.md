# Security

This workshop gives a model tools that read a project and propose Python edits.
The controls below are part of the exercise, not an optional extra.

## Reporting

If you find a way to escape the sandbox, skip the reviewer, or commit a secret,
open a private security report to the workshop maintainers. Do not file a
public issue that includes a working bypass.

## What the agent is allowed to do

* Read allowlisted text files under the project root (`.py`, `.md`, `.toml`, `.ini`, `.txt`).
* List those files.
* Run pytest in a copied tree.
* Submit a full-file replacement for an existing `ledgerkit/*.py` file.

## What it cannot do

* Write the original project directly. `stage_patch` writes the sandbox copy only.
* Commit that copy unless sandbox pytest exits 0 and every staged file was approved.
* Use a host shell. Pytest is started with a fixed argument list and `shell` set false.
* Send model text to `eval` or `exec`. Reviewer output is parsed with `json.loads`.
* Read or write hidden files, including `.env`.
* Follow `..`, absolute paths, or symlinks that leave the project root.
* Stage a file that fails the static policy (banned imports and calls include
  `subprocess`, `socket`, `eval`, `exec`, `open`, and `os.system`).
* Stage a file the reviewer rejects. A policy failure returns before the reviewer is called.
* Keep going past 8 repair iterations or 32 tool calls.
* See API keys. The child environment is a fresh map with `PATH` and Python flags only.

Network: the sandbox replaces `socket.create_connection` before pytest starts.
When `unshare --net --map-root-user` works, the child also runs in a network
namespace. Some containers block user namespaces. The socket block still applies.

## Reviewer and A2A

The reviewer is a second model with no write tools. The local server binds to
`127.0.0.1` unless `A2A_ALLOW_NONLOCAL_BIND=1`. Every route, including the agent
card, requires `Authorization: Bearer <token>`. The token is compared with
`secrets.compare_digest` and must be at least 16 characters. ADK's agent card
security fields are metadata. This app enforces the token itself.

The Cloud Run image sets `A2A_BIND_HOST=0.0.0.0` because the platform proxy
connects to the container network. The deploy scripts pass
`--no-allow-unauthenticated`, so Cloud Run IAM still rejects anonymous callers,
and the container still checks the bearer token. The token and the Gemini key
are mounted from Secret Manager. They are not baked into the image.

## Deploy identity

`deploy/iam.sh` creates one runtime service account and grants
`roles/secretmanager.secretAccessor` on two named secrets. It does not grant
`roles/editor` or `roles/owner`, and it does not grant `allUsers`.
`roles/aiplatform.user` is added only when you pass `--vertex`, which is the
role Agent Platform needs for the runtime to call Gemini without an API key.

## Scans

CI runs:

* `ruff check` and `ruff format --check`
* `pytest` (live test skipped)
* `bandit -r devfest_agent agents`
* `pip-audit`
* `gitleaks detect`

`bandit` reports `B404` and `B603` on the sandbox process spawn. Those two
lines carry `# nosec` because the calls are the sandbox boundary: the argument
vector is built in `sandbox.py`, `shell` is false, and a unit test walks the
AST to reject `shell=True`. There are no other bandit findings.

`pip-audit` on 22 November 2026 reported no known vulnerabilities for the
locked dependency set (`google-adk` 2.15.0, `a2a-sdk` 1.3.1, `google-genai`
2.34.0). The local package is not on PyPI, so pip-audit skips it.

## Out of scope

The static policy is a denylist. A determined model can still write Python that
the denylist misses. The sandbox timeout, the missing credentials, and the
network block are the backstop. Do not point this agent at an untrusted
repository or at a tree that contains secrets.

## Verification is outside the agent

* Held-out tests live in `verifier/hidden_tests/`. The agent's sandbox is a copy of `starter/` only, so no tool can read them.
* `verify.py` starts again from the original project and applies only the files the agent changed. A change to `tests/` shows up in `changed_files`, and the gate rejects it.
* The reviewer agent's verdict is advice. The gate in `verdict()` decides.

## Cloud Run

* Deployed with `--no-allow-unauthenticated`. Callers need an identity token.
* Runs as `fixer-runtime`, which holds `roles/aiplatform.user` and `roles/logging.logWriter` only.
* Gemini is reached through Vertex AI with that identity. No API key is stored in the service.
* One instance, one request at a time, 300 second timeout.
* It repairs only the fixture baked into the image and accepts no code from callers. Model-written code for that fixture still runs inside the service container, which is acceptable for this fixture and not for real repositories. See `docs/production.md`.
