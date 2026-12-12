#!/bin/bash
# Only synthetic JSONL and diagnostic records. No server logs or private project data.
set -euo pipefail
cd "$(dirname "$0")"
dest=results/2026-12-12/lab-07
mkdir -p "$dest"
rsync -a --include='*/' --include='*.jsonl' --include='record' --include='loaded' \
    --include='exit' --include='*.csv' --include='*.txt' --exclude='*' \
    jetson:qwen4/lab-07/ "$dest/"
python3 -B round7_summary.py "$dest" >"$dest/summary.tsv"
cat "$dest/summary.tsv"
