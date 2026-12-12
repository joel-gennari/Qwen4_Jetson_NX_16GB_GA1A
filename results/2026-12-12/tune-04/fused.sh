#!/bin/bash
set -eu
cd ~/qwen4
export PATH="${QWEN4_VENV:-$HOME/qwen4/.venv}/bin:/usr/local/cuda/bin:$PATH"
export LD_LIBRARY_PATH="/usr/local/cuda/lib64:${LD_LIBRARY_PATH:-}"
cd dot-experiment/iq2
test "$1" = build || test "$1" = verify
python ../../tune/monitor.py "../../tune-04/fused-$1.csv" nice -n 17 python -B build_fused.py "$1" t4
echo 'Completed'
