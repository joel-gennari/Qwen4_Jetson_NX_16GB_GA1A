#!/bin/bash
set -e
cd ~/qwen4
./coding_trial sparse3 sparse IQ1_M 3
./coding_trial short3 shortlist IQ1_M 3
./coding_trial short4 shortlist IQ1_M 4
./coding_trial short5p shortlist IQ1_M 5 --spec-draft-p-min 0.35
date
