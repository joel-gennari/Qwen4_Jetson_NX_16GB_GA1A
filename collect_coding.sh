#!/usr/bin/env bash
# Run from the Mac. Only public test cases from coding-02, never logs/ or model files.
set -euo pipefail
cd "$(dirname "$0")"
dest=results/2026-12-12/coding-02
mkdir -p "$dest"
rsync -a --exclude='*.pid' --exclude='pid' --exclude='server.log' --exclude='*.log' \
    --exclude='dispatch' --exclude='original/' --exclude='*.tmp' \
    jetson:qwen4/coding-02/ "$dest/"
python3 coding_summary.py "$dest" >"$dest/summary.tsv"
python3 workloads.py "$dest" >"$dest/tasks.tsv"
cat "$dest/summary.tsv"
