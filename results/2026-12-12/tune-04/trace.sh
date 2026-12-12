#!/bin/bash
set -eu
cd ~/qwen4
export PATH="${QWEN4_VENV:-$HOME/qwen4/.venv}/bin:/usr/local/cuda/bin:$PATH"
python tune/monitor.py tune-04/trace.csv ./tune/profile_cuda trace tuned
python tune/profile_summary.py tune-04/trace/cuda.sqlite >tune-04/trace/kernels.tsv
python tune/profile_summary.py tune-04/trace/cuda.sqlite --full >tune-04/trace/operators.tsv
head -10 tune-04/trace/kernels.tsv
