#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
PYTHONPATH="$ROOT/backend:$ROOT/ml" "$ROOT/.venv/bin/python" -m fraudpulse.train
echo "Retraining replaces artifacts/model.ubj and the numbers in docs if you do not keep the previous files."
