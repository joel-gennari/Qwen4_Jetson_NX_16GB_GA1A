#!/bin/bash
set -eu
cd ~/qwen4
out=context-05/wide
for i in {1..180}; do
    kill -0 "$(cat "$out/server.pid")"
    if [[ $(wc -l <"$out/long.jsonl") -eq 4 ]]; then
        date
        python tune/bench_once.py "$out" >"$out/code.jsonl"
        date
        exit 0
    fi
    sleep 2
done
exit 1
