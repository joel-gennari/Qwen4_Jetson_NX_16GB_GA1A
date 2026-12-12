#!/bin/bash
set -euo pipefail
cd ~/qwen4
for ((i=0; i<55; i++)); do
    if grep -qx Completed tune-04/fused-build.log && test -f tune-04/all_down/exit; then
        test "$(cat tune-04/all_down/exit)" = 0
        if pgrep -x llama-server; then exit 2; fi
        date
        bash tune-04/fused.sh verify
        date
        exit 0
    fi
    sleep 3
done
exit 1
