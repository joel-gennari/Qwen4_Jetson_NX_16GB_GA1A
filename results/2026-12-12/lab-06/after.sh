#!/usr/bin/env bash
set -eu
cd ~/qwen4
out=lab-06/b1024
for n in {1..60}; do
    if [[ $(wc -l < "$out/long.jsonl") == 5 ]]; then
        date
        python tune/bench_once.py "$out" >"$out/code.jsonl"
        date
        touch "$out/done"
        exit 0
    fi
    sleep 2
done
exit 1
