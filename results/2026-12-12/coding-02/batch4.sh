#!/bin/bash
set -e
cd ~/qwen4
while kill -0 "$(cat coding-02/batch3.pid)" 2>/dev/null && ! test -f coding-02/base6/exit; do sleep 2; done
test -f coding-02/base6/exit
EDITS=only ./coding_trial editPlain shortlist IQ1_M 3
EDITS=only LOOKUP=1 ./coding_trial edit24 shortlist IQ1_M 3 --spec-ngram-simple-size-n 8 --spec-ngram-simple-size-m 24
date
