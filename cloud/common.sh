# Shared settings for the Lab 6 scripts. Source this file, do not run it.
set -euo pipefail

if ! command -v gcloud >/dev/null 2>&1; then
  echo "gcloud is not installed here. Open Cloud Shell (https://shell.cloud.google.com),"
  echo "clone this repo there, and run the same command. Cloud Shell already has gcloud."
  exit 2
fi

PROJECT="${GOOGLE_CLOUD_PROJECT:-$(gcloud config get-value project 2>/dev/null || true)}"
if [[ -z "${PROJECT}" || "${PROJECT}" == "(unset)" ]]; then
  echo "Set the project first:  export GOOGLE_CLOUD_PROJECT=<project id from the slide>"
  exit 2
fi
REGION="${REGION:-asia-south1}"
RUNTIME_SA="${RUNTIME_SA:-fixer-runtime@${PROJECT}.iam.gserviceaccount.com}"
IMAGE="${WORKSHOP_IMAGE:-${REGION}-docker.pkg.dev/${PROJECT}/workshop/fixer:v1}"
# Workshop lane (Vertex AI): Flash, because the new project's Hydrogen quota is not open yet.
# Own-project lane (your key) sets Hydrogen in deploy_own.sh.
CLOUD_MODEL="${CLOUD_MODEL:-gemini-3.8-flash}"

raw_handle="${HANDLE:-$(gcloud config get-value account 2>/dev/null | cut -d@ -f1)}"
HANDLE="$(printf '%s' "${raw_handle}" | tr '[:upper:]' '[:lower:]' | tr -c 'a-z0-9-' '-' | sed 's/--*/-/g; s/^-//; s/-$//' | cut -c1-20)"
if [[ -z "${HANDLE}" ]]; then
  echo "Set HANDLE to a short name, for example: export HANDLE=asha"
  exit 2
fi
SERVICE="fixer-${HANDLE}"
