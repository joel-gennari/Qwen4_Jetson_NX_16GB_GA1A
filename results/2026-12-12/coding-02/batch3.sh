#!/bin/bash
set -e
cd ~/qwen4
while kill -0 "$(cat coding-02/batch2b.pid)" 2>/dev/null && ! test -f coding-02/dot3/exit; do sleep 2; done
test -f coding-02/dot3/exit
DRAFT=Q4_K_M ./coding_trial q4short3 shortlist IQ1_M 3
GGML_CUDA_GRAPH_OPT=1 ./coding_trial graph3 shortlist IQ1_M 3 || echo "Graph optimization failed"
FRESH=1 ./coding_trial base6 mixed IQ1_M 3
date
