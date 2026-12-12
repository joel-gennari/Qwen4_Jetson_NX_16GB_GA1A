#!/bin/bash
# Import only synthetic test results and numeric samples, never server logs.
set -euo pipefail
cd "$(dirname "$0")"
dest=results/2026-12-12/context-05
mkdir -p "$dest"
rsync -a --include='*/' --include='*.jsonl' --include='record' --include='loaded' \
    --include='exit' --include='*.csv' --include='*.txt' --include='*.sh' --include='short.py' \
    --exclude='*' jetson:qwen4/context-05/ "$dest/"
python3 context_summary.py "$dest" >"$dest/summary.tsv"
cat "$dest/summary.tsv"
