#!/bin/bash
set -euo pipefail
cd ~/qwen4
export PATH="${QWEN4_VENV:-$HOME/qwen4/.venv}/bin:/usr/local/cuda/bin:$PATH"
for n in {1..60}; do
  if [[ $(wc -l <context-05/after_long.log) == 2 && $(wc -l <context-05/wide/code.jsonl) == 8 ]]; then
    date
    touch context-05/wide/done
    for _ in {1..30}; do test -f context-05/wide/exit && break; sleep 1; done
    [[ $(cat context-05/wide/exit) == 0 ]]
    export NEXT=1
    date
    python tune/monitor.py context-05/next.csv ./context/trial next 32768 512 api code hold
    date
    exit 0
  fi
  sleep 2
done
exit 1
