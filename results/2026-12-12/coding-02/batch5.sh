#!/bin/bash
set -e
cd ~/qwen4
EDITS=only LOOKUP=1 ./coding_trial edit48 shortlist IQ1_M 3 --spec-ngram-simple-size-n 8 --spec-ngram-simple-size-m 48
FRESH=1 EDITS=1 LOOKUP=1 ./coding_trial lookup6 shortlist IQ1_M 3 --spec-ngram-simple-size-n 8 --spec-ngram-simple-size-m 24
date
