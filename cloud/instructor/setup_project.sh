#!/usr/bin/env bash
# One-time setup of the workshop Google Cloud project. Instructor only.
# Run it in Cloud Shell on 3 or 4 December, then rehearse `make deploy` as a test attendee.
#
#   export GOOGLE_CLOUD_PROJECT=devfest-blr-2026-fixer    # a NEW project, billing linked
#   export ATTENDEE_GROUP=devfest-blr-fixer@googlegroups.com   # attendees join this group
#   bash cloud/instructor/setup_project.sh
#
# Leave ATTENDEE_GROUP empty to set up a personal project (for example one paid
# by a credit coupon). Then only your own account is used.
set -euo pipefail

PROJECT="${GOOGLE_CLOUD_PROJECT:?set GOOGLE_CLOUD_PROJECT}"
REGION="${REGION:-asia-south1}"
GROUP="${ATTENDEE_GROUP:-}"
SA_NAME=fixer-runtime
SA="${SA_NAME}@${PROJECT}.iam.gserviceaccount.com"
IMAGE="${REGION}-docker.pkg.dev/${PROJECT}/workshop/fixer:v1"
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"

gcloud config set project "${PROJECT}" >/dev/null

echo "1/6 enable APIs"
gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com \
  aiplatform.googleapis.com iam.googleapis.com logging.googleapis.com

echo "2/6 runtime service account: Vertex AI and logs, nothing else"
gcloud iam service-accounts describe "${SA}" >/dev/null 2>&1 \
  || gcloud iam service-accounts create "${SA_NAME}" --display-name "DevFest fixer runtime"
for role in roles/aiplatform.user roles/logging.logWriter; do
  gcloud projects add-iam-policy-binding "${PROJECT}" --member "serviceAccount:${SA}" --role "${role}" \
    --condition None --quiet >/dev/null
done

echo "3/6 Artifact Registry repo"
gcloud artifacts repositories describe workshop --location "${REGION}" >/dev/null 2>&1 \
  || gcloud artifacts repositories create workshop --repository-format docker --location "${REGION}"

echo "4/6 build the workshop image once (attendees deploy it, they do not build it)"
# Projects in organizations created since 2024 give the default build account no roles
# (constraints/iam.automaticIamGrantsForDefaultServiceAccounts). Grant only what a build needs.
BUILD_SA="$(gcloud builds get-default-service-account --project "${PROJECT}" --format='value(serviceAccountEmail)' \
  | sed 's#.*/##')"
if [[ -n "${BUILD_SA}" ]]; then
  gcloud projects add-iam-policy-binding "${PROJECT}" --member "serviceAccount:${BUILD_SA}" \
    --role roles/cloudbuild.builds.builder --condition None --quiet >/dev/null
fi
# A fresh project can refuse the first build for a minute while new permissions spread.
for attempt in 1 2 3 4 5; do
  if gcloud builds submit "${ROOT}" --tag "${IMAGE}"; then break; fi
  [[ "${attempt}" == 5 ]] && exit 1
  echo "build refused, retrying in 30 s (attempt ${attempt}/5)"; sleep 30
done

if [[ -n "${GROUP}" ]]; then
  echo "5/6 attendee group ${GROUP}: deploy, invoke, read logs, use Vertex AI"
  for role in roles/run.developer roles/run.invoker roles/logging.viewer roles/artifactregistry.reader \
              roles/aiplatform.user roles/serviceusage.serviceUsageConsumer; do
    gcloud projects add-iam-policy-binding "${PROJECT}" --member "group:${GROUP}" --role "${role}" \
      --condition None --quiet >/dev/null
  done
  # Attendees may run services AS fixer-runtime, and only that account.
  gcloud iam service-accounts add-iam-policy-binding "${SA}" --member "group:${GROUP}" \
    --role roles/iam.serviceAccountUser --quiet >/dev/null
  # Needed only for `make deploy-source` (Cloud Build from the attendee's folder).
  if [[ "${ALLOW_SOURCE_DEPLOY:-0}" == "1" ]]; then
    for role in roles/run.sourceDeveloper roles/cloudbuild.builds.editor roles/storage.admin; do
      gcloud projects add-iam-policy-binding "${PROJECT}" --member "group:${GROUP}" --role "${role}" \
        --condition None --quiet >/dev/null
    done
  fi
else
  echo "5/6 no ATTENDEE_GROUP, personal project mode"
fi

echo "6/6 done"
cat <<MSG

Image: ${IMAGE}
Put these two lines on the Lab 6 slide:
  export GOOGLE_CLOUD_PROJECT=${PROJECT}
  make deploy

Before the room opens:
  * Set a budget alert on the billing account (Billing > Budgets), for example INR 5,000.
  * Cap Vertex AI requests per minute for the project in IAM & Admin > Quotas, so a
    runaway loop cannot burn the budget.
  * Deploy and call once from a NON-owner test account that is only in ${GROUP:-the group}.
  * Confirm ${CLOUD_MODEL:-gemini-4-hydrogen} answers on Vertex AI in this project:
      GOOGLE_GENAI_USE_VERTEXAI=TRUE GOOGLE_CLOUD_LOCATION=global make live
After the workshop: bash cloud/instructor/teardown.sh
MSG
