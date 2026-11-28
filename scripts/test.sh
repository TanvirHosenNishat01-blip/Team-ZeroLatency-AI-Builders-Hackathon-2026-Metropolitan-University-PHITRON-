#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
PYTHONPATH="$ROOT/backend:$ROOT/ml" "$ROOT/.venv/bin/python" -m pytest backend/tests -q
