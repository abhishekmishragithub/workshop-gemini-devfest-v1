#!/usr/bin/env bash
# Delete every workshop service and remove attendee access. Run after the session.
set -euo pipefail
PROJECT="${GOOGLE_CLOUD_PROJECT:?set GOOGLE_CLOUD_PROJECT}"
REGION="${REGION:-asia-south1}"
GROUP="${ATTENDEE_GROUP:-}"

for service in $(gcloud run services list --project "${PROJECT}" --region "${REGION}" \
                   --filter "metadata.labels.workshop=devfest-blr-2026" --format 'value(metadata.name)'); do
  echo "deleting ${service}"
  gcloud run services delete "${service}" --project "${PROJECT}" --region "${REGION}" --quiet
done

if [[ -n "${GROUP}" ]]; then
  for role in roles/run.developer roles/run.invoker roles/logging.viewer roles/artifactregistry.reader \
              roles/aiplatform.user roles/serviceusage.serviceUsageConsumer roles/run.sourceDeveloper \
              roles/cloudbuild.builds.editor roles/storage.admin; do
    gcloud projects remove-iam-policy-binding "${PROJECT}" --member "group:${GROUP}" --role "${role}" \
      --condition None --quiet >/dev/null 2>&1 || true
  done
fi
echo "Teardown done. Shut the project down when you no longer need the image: gcloud projects delete ${PROJECT}"
