#!/usr/bin/env bash
# Only public, measured benchmark data. Exclude binaries, traces and private logs.
set -euo pipefail
cd "$(dirname "$0")"
dest=results/2026-12-12/tune-04
mkdir -p "$dest"
rsync -a --include='*/' --include='results.jsonl' --include='turns.jsonl' --include='record' --include='loaded' \
    --include='telemetry' --include='exit' --include='*.csv' --include='*.tsv' --include='*.txt' --include='*.sh' \
    --exclude='*' jetson:qwen4/tune-04/ "$dest/"
python3 tune_summary.py "$dest" --cases >"$dest/summary.tsv"
cat "$dest/summary.tsv"
