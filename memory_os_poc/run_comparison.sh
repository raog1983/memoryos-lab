#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
: "${OPENAI_API_KEY:?Configure OPENAI_API_KEY}"
: "${OPENAI_MODEL:?Configure OPENAI_MODEL}"
python -m pip install -r requirements.txt
if [[ -n "${DATABASE_URL:-}" ]]; then
  python compare_experiment.py "$@"
else
  command -v docker >/dev/null
  trap 'docker compose down' EXIT
  docker compose up -d --wait
  DATABASE_URL='postgresql://memory_poc:disposable_poc_only@localhost:55432/memory_poc' python compare_experiment.py "$@"
fi
