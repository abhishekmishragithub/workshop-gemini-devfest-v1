#!/usr/bin/env bash
# Lab 6 in YOUR OWN Google Cloud project, no workshop group needed.
#
#   export GOOGLE_CLOUD_PROJECT=<your project id>   # billing linked; a free trial is fine
#   make deploy-own                                 # builds this folder with Cloud Build, 3 to 5 min
#
# The workshop lane reaches Gemini through Vertex AI with no key at all. New and
# free-trial billing accounts are often refused Gemini on Vertex AI, so this lane
# uses your AI Studio key instead, kept in Secret Manager, never in the image or
# in an environment variable you can read in the console.
#
# Everything else is the same: private service, its own service account, the
# same verifier, the same make cloud-call / cloud-private / cloud-shortcut / cloud-logs.
CLOUD_MODEL="${CLOUD_MODEL:-gemini-4-hydrogen}"
source "$(dirname "$0")/common.sh"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SECRET=gemini-api-key
SA_NAME="${RUNTIME_SA%%@*}"

KEY="${GEMINI_API_KEY:-${GOOGLE_API_KEY:-}}"
if [[ -z "${KEY}" && -f "${ROOT}/.env" ]]; then
  KEY="$(sed -n 's/^GEMINI_API_KEY=//p' "${ROOT}/.env" | tail -1 | tr -d '"'"'"' \r')"
fi
if [[ -z "${KEY}" ]]; then
  echo "No Gemini key. Put GEMINI_API_KEY=... in .env (https://aistudio.google.com/apikey), then rerun."
  exit 2
fi

echo "1/4 enable APIs in ${PROJECT} (first time takes a minute)"
gcloud services enable run.googleapis.com secretmanager.googleapis.com cloudbuild.googleapis.com \
  artifactregistry.googleapis.com logging.googleapis.com --project "${PROJECT}"

echo "2/4 service account ${SA_NAME}: reads one secret, nothing else"
gcloud iam service-accounts describe "${RUNTIME_SA}" --project "${PROJECT}" >/dev/null 2>&1 \
  || gcloud iam service-accounts create "${SA_NAME}" --project "${PROJECT}" --display-name "DevFest fixer runtime"

echo "3/4 store the key in Secret Manager as ${SECRET}"
if ! gcloud secrets describe "${SECRET}" --project "${PROJECT}" >/dev/null 2>&1; then
  gcloud secrets create "${SECRET}" --project "${PROJECT}" --replication-policy automatic >/dev/null
fi
printf '%s' "${KEY}" | gcloud secrets versions add "${SECRET}" --project "${PROJECT}" --data-file=- >/dev/null
# A new service account can take a few seconds to become visible to IAM.
for attempt in 1 2 3 4 5 6; do
  if gcloud secrets add-iam-policy-binding "${SECRET}" --project "${PROJECT}" \
       --member "serviceAccount:${RUNTIME_SA}" --role roles/secretmanager.secretAccessor \
       --condition None --quiet >/dev/null 2>&1; then break; fi
  [[ "${attempt}" == 6 ]] && { echo "Could not grant the secret to ${RUNTIME_SA}."; exit 1; }
  sleep 10
done

# Projects in new organizations give the default build account no roles.
BUILD_SA="$(gcloud builds get-default-service-account --project "${PROJECT}" \
  --format='value(serviceAccountEmail)' 2>/dev/null | sed 's#.*/##')"
if [[ -n "${BUILD_SA}" ]]; then
  gcloud projects add-iam-policy-binding "${PROJECT}" --member "serviceAccount:${BUILD_SA}" \
    --role roles/cloudbuild.builds.builder --condition None --quiet >/dev/null
fi

echo "4/4 deploy ${SERVICE} (private, model ${CLOUD_MODEL})"
deploy() {
  gcloud run deploy "${SERVICE}" \
    --source "${ROOT}" \
    --project "${PROJECT}" \
    --region "${REGION}" \
    --no-allow-unauthenticated \
    --service-account "${RUNTIME_SA}" \
    --max-instances 1 \
    --concurrency 1 \
    --timeout 300 \
    --cpu 1 \
    --memory 1Gi \
    --set-env-vars "GOOGLE_GENAI_USE_VERTEXAI=FALSE,FIXER_MODEL=${CLOUD_MODEL}" \
    --set-secrets "GEMINI_API_KEY=${SECRET}:latest" \
    --labels "workshop=devfest-blr-2026,owner=${HANDLE}" \
    --quiet
}
# In a new project the build role granted above can take a minute to apply.
DEPLOY_LOG="$(mktemp)"
for attempt in 1 2 3; do
  if deploy 2>&1 | tee "${DEPLOY_LOG}"; [[ "${PIPESTATUS[0]}" == 0 ]]; then break; fi
  if [[ "${attempt}" == 3 ]] || ! grep -q "missing required IAM permissions" "${DEPLOY_LOG}"; then
    rm -f "${DEPLOY_LOG}"; exit 1
  fi
  echo "The build permission is still applying. Retrying in 60 seconds (${attempt}/2)."
  sleep 60
done
rm -f "${DEPLOY_LOG}"
echo
echo "Deployed ${SERVICE} in your project. Next: make cloud-call"
echo "Clean up later: gcloud run services delete ${SERVICE} --region ${REGION} --project ${PROJECT}"
