#!/usr/bin/env bash
# Lab 6. Deploy your fixer as a PRIVATE Cloud Run service.
#
#   bash cloud/deploy.sh          deploy the prebuilt workshop image (about 30 s)
#   bash cloud/deploy.sh source   build this folder with Cloud Build, then deploy (3 to 5 min)
#
# What makes it production-shaped, flag by flag:
#   --no-allow-unauthenticated   nobody can call it without an identity token
#   --service-account            runs as fixer-runtime, which can call Vertex AI and nothing else
#   no API key                   Gemini is reached through Vertex AI with that identity
#   --max-instances / --concurrency / --timeout   a hard ceiling on spend and blast radius
source "$(dirname "$0")/common.sh"

MODE="${1:-image}"
case "${MODE}" in
  image)  ARTIFACT=(--image "${IMAGE}") ;;
  source) ARTIFACT=(--source "$(cd "$(dirname "$0")/.." && pwd)") ;;
  *) echo "usage: bash cloud/deploy.sh [image|source]"; exit 2 ;;
esac

echo "project ${PROJECT}  region ${REGION}  service ${SERVICE}  model ${CLOUD_MODEL}"
set -x
gcloud run deploy "${SERVICE}" \
  "${ARTIFACT[@]}" \
  --project "${PROJECT}" \
  --region "${REGION}" \
  --no-allow-unauthenticated \
  --service-account "${RUNTIME_SA}" \
  --max-instances 1 \
  --concurrency 1 \
  --timeout 300 \
  --cpu 1 \
  --memory 1Gi \
  --set-env-vars "GOOGLE_GENAI_USE_VERTEXAI=TRUE,GOOGLE_CLOUD_PROJECT=${PROJECT},GOOGLE_CLOUD_LOCATION=global,FIXER_MODEL=${CLOUD_MODEL}" \
  --labels "workshop=devfest-blr-2026,owner=${HANDLE}" \
  --quiet
set +x
echo
echo "Deployed ${SERVICE}. Next: make cloud-call"
