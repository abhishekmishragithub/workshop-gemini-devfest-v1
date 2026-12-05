# Setup, before Saturday 5 December

About 10 minutes at home. The venue Wi-Fi is a backup, not the install path. The first `uv sync` downloads around 200 MB.

## 1. Install

* Python 3.11 or newer
* Git
* uv: https://docs.astral.sh/uv/getting-started/installation/
* A code editor

Windows works from PowerShell. If anything fights you, use WSL or skip the laptop and use Cloud Shell on the day (step 5).

## 2. Clone and check

```bash
git clone https://github.com/abhishekmishragithub/workshop-gemini-devfest-v1.git
cd workshop-gemini-devfest-v1
uv sync --locked
cp .env.example .env
make check
```

No `make`? Use `uv run python -m workshop doctor`.

A good check ends like this:

```text
starter      tests fail, as they should
workshop     ... passed, 1 skipped
DOCTOR_OK
```

The starter tests are meant to fail. That is the bug you will fix.

## 3. Get a free Gemini API key

1. Open https://aistudio.google.com/apikey and create a key. A free key is enough.
2. Paste it into `.env` as `GEMINI_API_KEY=...`. Never in chat, slides, or a commit. `.env` is gitignored.
3. Run `make live`. You want `LIVE_OK`.

No key, or `make live` fails? You can still do every lab. They fall back to a scripted model and say so.

## 4. Optional: the deploy lab (Lab 6)

Lab 6 deploys your agent as a private Cloud Run service. In the room it is a demo. You can run it on the day if you are fast, or at home. Steps 1 to 3 are all you need for the hands-on labs.

There are two ways to run it. Pick one.

* **Workshop project, no card.** Join **https://groups.google.com/g/gemini-worskhop** with the Google account you will use. It gives that account access to the workshop Google Cloud project. Join early, because access can take a while to apply.
* **Your own project.** Use any Google Cloud project with billing linked (a free trial works) and the key from step 3. DevFest attendees can claim a free event credit at https://g.dev/credits/promo-68df5a616b8cf876, which creates a project with temporary billing. `make deploy-own` stores the key in Secret Manager and builds the service in your project. No group needed.

Either way, open https://shell.cloud.google.com with that Google account once. If you see a terminal, you are ready. Lab 6 runs there. Full steps: [FOLLOW_ALONG.md](FOLLOW_ALONG.md#lab-6-deploy-it-privately-run-later-optional).

## On the day

* Charged laptop, charger.
* Do not upgrade any package. The versions are pinned on purpose.
* If install is still running when we start, follow along with `SOLUTION=1` and `MOCK=1`.
* Step by step for every lab: [FOLLOW_ALONG.md](FOLLOW_ALONG.md).
