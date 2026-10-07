#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest test_model test_evaluation -v
if [[ -n "${DATABASE_URL:-}" ]]; then
  python run_integration.py
else
  command -v docker >/dev/null
  trap 'docker compose down' EXIT
  docker compose up -d --wait
  DATABASE_URL='postgresql://memory_poc:disposable_poc_only@localhost:55432/memory_poc' python run_integration.py
fi
