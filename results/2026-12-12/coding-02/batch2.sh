#!/bin/bash
set -e
cd ~/qwen4
while kill -0 "$(cat coding-02/batch1.pid)" 2>/dev/null && ! test -f coding-02/short5p/exit; do sleep 2; done
test -f coding-02/short5p/exit
python build_coding.py fast
python penalty_check.py fast
./coding_trial fast3 fast IQ1_M 3
./coding_trial otherS shortlist IQ1_S 3
./coding_trial otherXXS shortlist IQ2_XXS 3
LD_LIBRARY_PATH="$PWD/dot-experiment/r1:${LD_LIBRARY_PATH:-}" ./coding_trial dot3 shortlist IQ1_M 3
date
