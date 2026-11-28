#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT/backend"
PYTHONPATH="$ROOT/backend:$ROOT/ml" "$ROOT/.venv/bin/uvicorn" app.main:app --host 127.0.0.1 --port 8000
