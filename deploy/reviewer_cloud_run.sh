#!/usr/bin/env bash
# Build the reviewer image and deploy it privately to Cloud Run.
# IAM blocks anonymous callers. The container also requires A2A_AUTH_TOKEN.
# Default is a dry run. Pass --apply to submit the build and deploy.
set -euo pipefail

APPLY=0
if [[ "${1:-}" == "--apply" ]]; then
  APPLY=1
elif [[ -n "${1:-}" ]]; then
  echo "unknown argument: $1" >&2
  exit 2
fi

: "${GOOGLE_CLOUD_PROJECT:?Set GOOGLE_CLOUD_PROJECT}"
: "${GOOGLE_CLOUD_LOCATION:?Set GOOGLE_CLOUD_LOCATION}"
: "${SERVICE_ACCOUNT:?Set SERVICE_ACCOUNT to the runtime service account email}"

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
IMAGE="${IMAGE:-${GOOGLE_CLOUD_LOCATION}-docker.pkg.dev/${GOOGLE_CLOUD_PROJECT}/devfest/reviewer:workshop}"

echo "Image: ${IMAGE}"
echo "Planned commands:"
echo "  gcloud artifacts repositories create devfest --repository-format=docker --location=${GOOGLE_CLOUD_LOCATION} --project=${GOOGLE_CLOUD_PROJECT}"
echo "  gcloud builds submit ${ROOT} --project=${GOOGLE_CLOUD_PROJECT} --config=${ROOT}/deploy/cloudbuild.yaml --substitutions=_IMAGE=${IMAGE}"
echo "  gcloud run deploy devfest-reviewer --project=${GOOGLE_CLOUD_PROJECT} --region=${GOOGLE_CLOUD_LOCATION} --image=${IMAGE} --no-allow-unauthenticated --service-account=${SERVICE_ACCOUNT} --set-secrets=GEMINI_API_KEY=devfest-gemini-api-key:latest,GOOGLE_API_KEY=devfest-gemini-api-key:latest,A2A_AUTH_TOKEN=devfest-a2a-auth-token:latest --set-env-vars=A2A_BIND_HOST=0.0.0.0,A2A_ALLOW_NONLOCAL_BIND=1"

if [[ "$APPLY" -eq 0 ]]; then
  echo "Dry run only. Re-run with --apply to build and deploy."
  exit 0
fi

if ! gcloud artifacts repositories describe devfest \
  --location="${GOOGLE_CLOUD_LOCATION}" \
  --project="${GOOGLE_CLOUD_PROJECT}" >/dev/null 2>&1; then
  gcloud artifacts repositories create devfest \
    --repository-format=docker \
    --location="${GOOGLE_CLOUD_LOCATION}" \
    --project="${GOOGLE_CLOUD_PROJECT}"
fi

gcloud builds submit "$ROOT" \
  --project="${GOOGLE_CLOUD_PROJECT}" \
  --config="${ROOT}/deploy/cloudbuild.yaml" \
  --substitutions="_IMAGE=${IMAGE}"

gcloud run deploy devfest-reviewer \
  --project="${GOOGLE_CLOUD_PROJECT}" \
  --region="${GOOGLE_CLOUD_LOCATION}" \
  --image="${IMAGE}" \
  --no-allow-unauthenticated \
  --service-account="${SERVICE_ACCOUNT}" \
  --set-secrets="GEMINI_API_KEY=devfest-gemini-api-key:latest,GOOGLE_API_KEY=devfest-gemini-api-key:latest,A2A_AUTH_TOKEN=devfest-a2a-auth-token:latest" \
  --set-env-vars="A2A_BIND_HOST=0.0.0.0,A2A_ALLOW_NONLOCAL_BIND=1"
