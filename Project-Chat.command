#!/bin/bash
# Keep this terminal open while using the Mac project chat.
set -euo pipefail
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
cd "$(dirname "$0")"
resident=0
if [[ ${1:-} == --resident ]]; then
    resident=1
    shift
elif [[ ${1:-} == --lab ]]; then
    export QWEN4_EXPERIMENTAL_LAB=1
    shift
fi
root=${1:-$(osascript -e 'POSIX path of (choose folder with prompt "Choose a Git project for Qwen4" default location (path to desktop folder))')}
git -C "$root" rev-parse --is-inside-work-tree | grep -qx true
if (( resident )); then
    exec python3 -B chat/server.py --resident "$root"
fi
./Qwen4.command --no-browser
exec python3 -B chat/server.py "$root"
