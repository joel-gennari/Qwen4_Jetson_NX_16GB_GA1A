#!/bin/bash
set -euo pipefail
cd ~/qwen4
export PATH="${QWEN4_VENV:-$HOME/qwen4/.venv}/bin:/usr/local/cuda/bin:$PATH"
run_trial() {
   echo "$* $(date)"
   python tune/monitor.py "tune-04/$1.csv" ./tune/trial "$@"
   cat "tune-04/$1/exit"
}
run_trial original
run_trial cuda iq2
run_trial compact compact
run_trial checkpoint checkpoint
date
