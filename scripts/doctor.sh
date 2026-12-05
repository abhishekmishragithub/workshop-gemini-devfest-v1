#!/usr/bin/env bash
# Kept for old instructions. The doctor is now Python so it also runs on Windows.
set -euo pipefail
cd "$(dirname "$0")/.."
uv run python -m workshop doctor
