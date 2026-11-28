#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT/backend"
PYTHONPATH="$ROOT/backend:$ROOT/ml" "$ROOT/.venv/bin/alembic" upgrade head
