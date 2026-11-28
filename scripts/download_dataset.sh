#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/datasets/creditcard.csv"
EXPECTED="76274b691b16a6c49d3f159c883398e03ccd6d1ee12d9d8ee38f4b4b98551a89"
mkdir -p "$ROOT/datasets"
curl -fsSL -o "$OUT" https://storage.googleapis.com/download.tensorflow.org/data/creditcard.csv
ACTUAL="$(sha256sum "$OUT" | awk '{print $1}')"
if [[ "$ACTUAL" != "$EXPECTED" ]]; then
  echo "SHA-256 mismatch: $ACTUAL" >&2
  exit 1
fi
echo "OK $ACTUAL"
