#!/usr/bin/env bash
# Read the last log lines of your service.
source "$(dirname "$0")/common.sh"
gcloud run services logs read "${SERVICE}" --project "${PROJECT}" --region "${REGION}" --limit 30 2>/dev/null \
  || gcloud beta run services logs read "${SERVICE}" --project "${PROJECT}" --region "${REGION}" --limit 30
