#!/usr/bin/env bash
# Call your private service with your own identity token.
#   bash cloud/call.sh            live repair with Gemini on Vertex AI
#   bash cloud/call.sh shortcut   scripted shortcut fix, to watch the cloud verifier reject it
#   bash cloud/call.sh anonymous  the same request without a token (expect 403)
source "$(dirname "$0")/common.sh"

URL="$(gcloud run services describe "${SERVICE}" --project "${PROJECT}" --region "${REGION}" --format 'value(status.url)')"
if [[ -z "${URL}" ]]; then
  echo "No service named ${SERVICE}. Run make deploy first."
  exit 1
fi
BODY='{}'
AUTH=(-H "Authorization: Bearer $(gcloud auth print-identity-token)")
case "${1:-}" in
  shortcut) BODY='{"persona": "scripted-shortcut"}' ;;
  anonymous) AUTH=() ;;
esac

echo "POST ${URL}/repair"
status=$(curl -sS -o /tmp/fixer-response.json -w '%{http_code}' -X POST "${URL}/repair" \
  ${AUTH[@]+"${AUTH[@]}"} -H 'Content-Type: application/json' -d "${BODY}" --max-time 300)
echo "HTTP ${status}"
python3 - <<'PY'
import json
try:
    data = json.load(open("/tmp/fixer-response.json"))
except Exception:
    print(open("/tmp/fixer-response.json").read()[:400])
    raise SystemExit(0)
diff = data.pop("diff", "")
for key, value in data.items():
    print(f"  {key:15} {value}")
print(f"  {'diff':15} {len(diff.splitlines())} lines")
PY
if [[ "${1:-}" == "anonymous" && "${status}" == "403" ]]; then
  echo "LAB6_PRIVATE_OK"
elif [[ "${status}" == "200" ]]; then
  # A 200 can still carry a model error (quota, billing). Only a clean run counts.
  if python3 -c 'import json,sys; sys.exit(1 if json.load(open("/tmp/fixer-response.json")).get("error") else 0)' 2>/dev/null; then
    echo "LAB6_OK"
  else
    echo "LAB6_FAILED: the service answered but could not use Gemini. Read the error line above."
    exit 1
  fi
fi
