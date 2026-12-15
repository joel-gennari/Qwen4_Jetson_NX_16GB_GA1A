#!/bin/bash
# Double-click to launch GA1A from this checkout over the private model tunnel.
set -euo pipefail
if [[ "${1:-}" == --power-status ]]; then
    [[ $# == 1 ]] || { echo "Power status is read only." >&2; exit 2; }
    exec python3 -B "$(dirname "$0")/chat/power.py" --ssh
fi
if [[ "${1:-}" == --resident ]]; then
    export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
    exec python3 -B "$(dirname "$0")/chat/server.py" --resident
fi
port=8094
socket="$HOME/.ssh/qwen4-control"
if [[ -r "$HOME/.config/qwen4/control-socket" ]]; then
    IFS= read -r socket <"$HOME/.config/qwen4/control-socket"
    [[ "$socket" == "$HOME"/.ssh/* ]] || exit 2
fi
if [[ "${1:-}" == stop ]]; then
    if ssh -S "$socket" -O check jetson 2>/dev/null; then
        ssh -S "$socket" -O exit jetson
    fi
    exec ssh jetson '~/qwen4/qwen4 stop'
fi
case "${1:-}" in
    --boost72) ssh jetson '~/qwen4/qwen4 start boost72' ;;
    --boost) ssh jetson '~/qwen4/qwen4 start boost' ;;
    --t7) ssh jetson '~/qwen4/qwen4 start t7' ;;
    --wide) ssh jetson '~/qwen4/qwen4 start wide' ;;
    --fast) ssh jetson '~/qwen4/qwen4 start fast' ;;
    --project) ssh jetson '~/qwen4/qwen4 start project' ;;
    --tuned)  ssh jetson '~/qwen4/qwen4 start tuned' ;;
    --auto)   ssh jetson '~/qwen4/qwen4 start auto' ;;
    --edits)  ssh jetson '~/qwen4/qwen4 start edits' ;;
    --coding) ssh jetson '~/qwen4/qwen4 start coding' ;;
    --no-browser|--raw|--lab|'') ssh jetson '~/qwen4/qwen4 start' ;;
    *) echo "Usage: Qwen4.command [--power-status|--boost|--boost72|--t7|--wide|--fast|--project|--tuned|--auto|--edits|--coding|--no-browser|--raw|--lab|--resident|stop]" >&2; exit 2 ;;
esac
if ! ssh -S "$socket" -O check jetson 2>/dev/null; then
    ssh -fNM -S "$socket" -o ExitOnForwardFailure=yes -o ServerAliveInterval=30 \
        -L "127.0.0.1:$port:127.0.0.1:8094" jetson
fi
curl -fsS --max-time 10 "http://127.0.0.1:$port/health" >/dev/null
case "${1:-}" in
    --no-browser) echo "Qwen4 is available at http://127.0.0.1:$port/"; exit 0 ;;
    --raw) exec open "http://127.0.0.1:$port/" ;;
    --lab) export QWEN4_EXPERIMENTAL_LAB=1 ;;
esac
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
exec python3 -B "$(dirname "$0")/chat/server.py"
