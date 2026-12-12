#!/bin/bash
set -e
cd ~/qwen4
./coding_trial otherS shortlist IQ1_S 3
./coding_trial otherXXS shortlist IQ2_XXS 3
LD_LIBRARY_PATH="$PWD/dot-experiment/r1:${LD_LIBRARY_PATH:-}" ./coding_trial dot3 shortlist IQ1_M 3
date
