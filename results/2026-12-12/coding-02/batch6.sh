#!/bin/bash
set -e
cd ~/qwen4
while kill -0 "$(cat coding-02/batch5.pid)" 2>/dev/null && ! test -f coding-02/lookup6/exit; do sleep 2; done
test -f coding-02/lookup6/exit
FRESH=1 ./coding_trial short6 shortlist IQ1_M 3
EDITS=1 LOOKUP=1 FRESH=1 ./coding_trial hybrid6 shortlist IQ1_M 3 --spec-ngram-simple-size-n 16 --spec-ngram-simple-size-m 48
date
