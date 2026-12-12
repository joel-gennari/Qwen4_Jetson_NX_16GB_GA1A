#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="${QWEN4_VENV:-$HOME/qwen4/.venv}/bin:/usr/local/cuda/bin:$PATH"
umask 077
[[ $1 =~ ^[a-z0-9_]+$ && $2 =~ ^[0-9]+$ && $3 =~ ^(128|256|512)$ ]]
out="lab-06/$1"
mkdir "$out"
exec 9>runs/lock
flock -n 9
if ss -lntH 'sport = :18094' | grep -q . || pgrep -x llama-server >/dev/null || pgrep -f "${QWEN4_BUSY_PATTERN:-[p]ython.*(train|series[0-9]+|experiment)}" >/dev/null; then exit 1; fi
sha256sum -c tuned.sha256
export QWEN4_MIXED=1 QWEN4_BUILD=shortlist GGML_CUDA_GRAPH_CHUNK_SIZE=512
export LD_LIBRARY_PATH="$PWD/dot-experiment/iq2/t4:$PWD/tune/compact:$PWD/router/r2"
if [[ ${NEXT:-0} == 1 ]]; then
    sha256sum -c project.sha256
    export LD_LIBRARY_PATH="$PWD/dot-experiment/next/t5:$LD_LIBRARY_PATH"
fi
if [[ -n ${CANDIDATE:-} ]]; then export LD_LIBRARY_PATH="$PWD/$CANDIDATE:$LD_LIBRARY_PATH"; fi
if [[ ${TAIL128:-0} == 1 ]]; then export LD_LIBRARY_PATH="$PWD/router/r6:$LD_LIBRARY_PATH"; fi
cmd=(./serve IQ1_M 0 "$2" 18094 -b "$BATCH" -ub "$BATCH" --temp 0 --spec-ngram-simple-size-n 8 --spec-ngram-simple-size-m 48
     -md models/dflash-Qwen4-35B-A3B-Q8_0.gguf --spec-type ngram-simple,draft-dflash2 --spec-draft-n-max "$DEPTH")
{ date; echo "$LD_LIBRARY_PATH"; printf '%q' "${cmd[0]}"; printf ' %q' "${cmd[@]:1}"; echo; } >"$out/record"
"${cmd[@]}" >"$out/server.log" 2>&1 &
pid=$!
echo "$pid" >"$out/server.pid"
cleanup(){
    rc=$?
    trap - EXIT
    kill -TERM "$pid" 2>/dev/null || true
    wait "$pid" || true
    echo "$rc" >"$out/exit"
    date >>"$out/record"
}
trap cleanup EXIT
trap 'exit 130' TERM INT
for _ in {1..120}; do
    kill -0 "$pid" || { tail -8 "$out/server.log"; exit 1; }
    if curl -fs --max-time 1 http://127.0.0.1:18094/health >/dev/null; then
        awk -v p="$PWD/" 'index($NF,p)==1 {print substr($NF,length(p)+1)}' "/proc/$pid/maps" |sort -u >"$out/loaded"
        grep -E '(n_ctx_slot|n_ctx |n_ubatch |KV buffer size|RS buffer size|compute buffer size)' "$out/server.log" >"$out/allocations.txt" || true
        shift 3
        for action in "$@"; do
            case "$action" in
                code) python tune/bench_once.py "$out" >"$out/code.jsonl";;
                api) sed 's|127.0.0.1:8094|127.0.0.1:18094|g' context/check_api.py | python - >"$out/api.jsonl";;
                long) python context/probe.py 28000 --edit >"$out/long.jsonl";;
                hold) for _ in {1..600}; do kill -0 "$pid"; [[ ! -e "$out/done" ]] || break; sleep 1; done;;
                *) exit 2;;
            esac
        done
        exit 0
    fi
    sleep 1
done
exit 1
