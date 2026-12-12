#!/bin/bash
set -e
cd ~/qwen4
export PATH=${QWEN4_VENV:-$HOME/qwen4/.venv}/bin:/usr/local/cuda/bin:$PATH
for n in {1..240}; do
    if ! kill -0 "$(cat logs/build.pid)" 2>/dev/null && ! kill -0 "$(cat logs/download.pid)" 2>/dev/null; then
        break
    fi
    sleep 10
done
if [ ! -x llama.cpp/build/bin/llama-server ] || [ "$(wc -l <models/SHA256SUMS)" -lt 4 ]; then echo "incomplete prerequisites"; exit 1; fi
llama.cpp/build/bin/llama-server --version
date
for q in IQ1_S IQ1_M IQ2_XXS; do
  if pgrep -f "${QWEN4_BUSY_PATTERN:-[p]ython.*(train|series[0-9]+|experiment)}" >/dev/null; then echo 'research active'; exit 1; fi
  ./trial "$q" 0 4096
  python summarize.py runs
  sleep 3
done
date
