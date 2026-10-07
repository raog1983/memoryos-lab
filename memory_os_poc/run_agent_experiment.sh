#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
: "${OPENAI_API_KEY:?Configure OPENAI_API_KEY no ambiente local}"
: "${OPENAI_MODEL:?Configure OPENAI_MODEL com um modelo disponível na sua conta}"
trap 'docker compose down' EXIT
docker compose up -d --wait
python -m pip install -r requirements.txt
DATABASE_URL='postgresql://memory_poc:disposable_poc_only@localhost:55432/memory_poc' python agent_experiment.py
