#!/usr/bin/env bash
# Live eval. Requires GEMINI_API_KEY or GOOGLE_API_KEY. Not used by CI.
set -euo pipefail
if [[ -z "${GEMINI_API_KEY:-}" && -z "${GOOGLE_API_KEY:-}" ]]; then
  echo "No Gemini key is set, so the live eval is not started." >&2
  echo "That is expected on a free laptop. This stretch eval needs a key (about 15 model calls)." >&2
  exit 2
fi
if [[ -n "${GEMINI_API_KEY:-}" && -z "${GOOGLE_API_KEY:-}" ]]; then
  export GOOGLE_API_KEY="${GEMINI_API_KEY}"
fi
export PROJECT_ROOT="${PROJECT_ROOT:-starter}"
exec uv run adk eval \
  agents/fixer \
  evals/fixer.evalset.json \
  --config_file_path evals/test_config.json \
  --print_detailed_results \
  "$@"
