#!/bin/bash
# Import only synthetic test results and numeric samples, never server logs.
set -euo pipefail
cd "$(dirname "$0")"
dest=results/2026-12-12/lab-06
mkdir -p "$dest"
rsync -a --include='*/' --include='*.jsonl' --include='record' --include='loaded' \
    --include='exit' --include='*.csv' --include='*.txt' --include='*.sh' \
    --exclude='*' jetson:qwen4/lab-06/ "$dest/"
python3 context_summary.py "$dest" >"$dest/summary.tsv"
cat "$dest/summary.tsv"
if [[ -s "$dest/live/sustained.jsonl" ]]; then
    python3 lab_stats.py "$dest" >"$dest/pooled.tsv"
    cat "$dest/pooled.tsv"
fi
