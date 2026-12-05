# Instructor: Google Cloud setup, access and cost

Lab 6 is a real deploy for every attendee. Cloud Run needs a project with billing, and most attendees will not have one. Pick one of the two options below by Wednesday 3 December.

## Option A, preferred if GDG can get them: credit coupons

GDG organisers can request Google Cloud credits for events. If each attendee gets a coupon, they redeem it into their own billing account (no card), create a project, and run:

```bash
export GOOGLE_CLOUD_PROJECT=<their project>
bash cloud/instructor/setup_project.sh      # personal mode: leave ATTENDEE_GROUP unset
make deploy-source
```

Costs you nothing. Downside: redemption plus setup takes 10 minutes per person, so it must happen before the session, not in it.

## Option B, fully in your control: one shared workshop project

You own one new project with billing. Attendees join a Google Group, and the group gets narrow roles in that project. Everyone deploys their own `fixer-<handle>` service from one prebuilt image, and Cloud Run calls Gemini through Vertex AI with a service account. No API key exists anywhere in the cloud path.

```bash
# in Cloud Shell, as the project owner
export GOOGLE_CLOUD_PROJECT=devfest-blr-2026-fixer
export ATTENDEE_GROUP=<your-group>@googlegroups.com
bash cloud/instructor/setup_project.sh
```

The group gets `run.developer`, `run.invoker`, `logging.viewer`, `artifactregistry.reader`, `aiplatform.user`, `serviceusage.serviceUsageConsumer`, and `iam.serviceAccountUser` on `fixer-runtime` only. Not owner, not editor. Add `ALLOW_SOURCE_DEPLOY=1` only if you want attendees to build their own images, which adds Cloud Build roles and 3 to 5 minutes per deploy.

The Google Group: create it at groups.google.com, set "who can join" to anyone with the link, put the link in SETUP.md. Ask attendees to join by Friday evening, because group membership can take a while to reach IAM.

After the session:

```bash
bash cloud/instructor/teardown.sh
```

## What it costs (Option B)

Estimates from list prices on 1 December 2026 and the token counts of a ledgerkit repair (about 5 model calls, roughly 15k input and 5k output tokens with thinking). Replace them with your rehearsal numbers from `make lab5`.

| Item | Per attendee | 100 attendees |
| --- | --- | --- |
| Lab 6 on Vertex AI, two cloud repairs on Hydrogen | about $0.12 | about $12 |
| Labs 1 to 5, if attendees also use Vertex in Cloud Shell instead of their free key | about $0.25 | about $25 |
| Cloud Run CPU and memory | within the free tier | under $1 |
| One Cloud Build of the image, Artifact Registry storage | | under $1 |
| Your rehearsal and the Hydrogen vs Flash-Lite benchmark | | $2 to $5 |

Realistic total: **$20 to $50, about INR 2,000 to 4,500.** Set a budget alert at INR 5,000 and cap Vertex AI requests per minute in Quotas so a stuck loop cannot run away. Budget alerts notify, they do not stop spend. The quota cap does.

## Free tier, what to check on 2 December

Free-tier limits are per project and are shown, per model, on the AI Studio rate-limit page when you are signed in. Third-party posts quote numbers as low as 5 requests per minute and 20 requests per day for Hydrogen. Google does not publish a fixed figure, so check yours.

A full attendee path on the free key costs about 20 Hydrogen requests: `make live` 1, Lab 1 about 3, Lab 2 about 5, Lab 4 uses the reviewer model, Lab 5 two runs about 10. If your page shows a daily limit near 20, tell attendees to run Lab 5 on Flash-Lite, which has its own quota:

```bash
make lab5 RUNS=2 MODELS=gemini-3.5-flash-lite
```

and show your Hydrogen rehearsal numbers on the slide.

## Billing must be a full account, not a free trial

Gemini on Vertex AI refuses free-trial billing accounts with `403 Access requires an eligible paid billing account`. It can answer the first few calls and then start refusing. In Billing, choose **Activate full account** before rehearsal. The remaining trial credit carries over.

Projects in organizations created since 2024 give the default build service account no roles. `setup_project.sh` grants it `roles/cloudbuild.builds.builder` and retries the first build while new permissions spread.

## Things to verify in the real project (cannot be checked from here)

1. `gemini-4-hydrogen` answers on Vertex AI with location `global`:
   `GOOGLE_GENAI_USE_VERTEXAI=TRUE GOOGLE_CLOUD_LOCATION=global make live`
2. A test account that is only in the group can `make deploy`, `make cloud-call`, `make cloud-logs`.
3. `make cloud-private` returns 403.
4. The service shows `verified: True` and the shortcut shows `verified: False`.
