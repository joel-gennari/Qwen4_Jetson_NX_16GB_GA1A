#!/bin/bash
set -e
cd ~/qwen4
while kill -0 "$(cat coding-02/batch6.pid)" 2>/dev/null && ! test -f coding-02/hybrid6/exit; do sleep 2; done
./cache_probe
date
