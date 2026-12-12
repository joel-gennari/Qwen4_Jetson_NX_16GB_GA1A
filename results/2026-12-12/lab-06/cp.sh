#!/bin/bash
set -euo pipefail
cd ~/qwen4
export PATH=${QWEN4_VENV:-$HOME/qwen4/.venv}/bin:/usr/local/cuda/bin:$PATH
for i in {1..90}; do
 if [[ -f lab-06/b1024/exit ]] && ! pgrep -x llama-server >/dev/null; then
    date
    python tune/monitor.py lab-06/cp.csv nice -n 16 python -B lab/checkpoint.py r6
    date
    exit 0
 fi
 sleep 1
done
exit 1
