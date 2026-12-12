# Round 24 · Switch drafting without reloading the model

**The private 32K server can switch drafting on each turn.** All 12 successful completions ran under one process with the same start time. They included three requests with zero proposals, four different positive limits and a return to ordinary edit lookup. Moving between these settings required no reload. The test still paid a single 20 s startup for the private server and restored normal boost at the end.

[Protocol](PLAN.md) · [Client](client.py) · [Records](../../results/2026-12-13/lab-24/switch/records.json) · [Summary](../../results/2026-12-13/lab-24/switch/summary.json)

## What the switch controls

The pinned server ignores both `speculative.n_max=0` and `speculative.type="none"` on these chat requests. The upstream schema disables the request controls, and the r6 slot's draft allowance depends on remaining context and output space. Always check for `qwen4_depth_max: 4` in `GET /props` before offering the [private library](build.py)'s top-level `qwen4_depth` on `POST /v1/chat/completions`.

| Field | Effect |
| --- | --- |
| Omitted | Preserve the r6 route and full allowance, including edit lookup up to 48. |
| Integer 0 | Skip draft dispatch entirely for the request. Generate directly with the target. |
| Integer 1–4 | Limit proposal tokens reaching each verification step. This applies to lookup too. |
| Other values | HTTP 400 for all tested cases, including JSON null and false. |

The DFlash model stays loaded and its auxiliary context still receives updates. Its internal block size remains four at positive caps. Zero proposals therefore isolates speculative verification while retaining the 32K runtime and memory footprint. The old isolated Direct profile uses a different context and no draft model. Its coding results need separate validation here. Existing routing overrides still apply. Use `qwen4_mode="coding"` to exclude edit lookup in a DFlash comparison.

## Control checks on the Jetson

Three alternating pairs used two number sequences and one edit. Greedy sampling, seed 1, thinking off, 80-token limit, zero cached prompt tokens. The edit ran in reverse order. All replies stopped normally, passed strict JSON integer checks and matched within each pair and across builds. Paired timings exclude warm-up, model loads, negative tests, the width sweep and the final return to defaults. Generation rate divides total generated tokens by summed generation seconds.

| Server | Request | Proposed by case | Accepted by case | Tokens | Generation t/s | Wall |
| --- | --- | --- | --- | ---: | ---: | ---: |
| Stock boost | Default | 28 / 56 / 32 | 24 / 40 / 32 | 117 | 56.92 | 4.053 s |
| Stock boost | Speculative overrides | 28 / 56 / 32 | 24 / 40 / 32 | 117 | 55.51 | 4.099 s |
| Private | Default | 28 / 56 / 32 | 24 / 40 / 32 | 117 | 54.23 | 4.185 s |
| Private | Depth zero | 0 / 0 / 0 | 0 / 0 / 0 | 117 | 16.61 | 9.071 s |

These tiny, repetitive cases check transport and actual proposal activity. They cannot establish a coding gain, sustained throughput or the precise savings on a real chat. The client checked streaming counters against the private slot log. All three depth-zero requests recorded zero rounds and zero peak width. Limits 1, 2, 3 and 4 reached those exact peak widths. The final ordinary edit returned to peak width 48 and accepted 40 of 56 proposals. All six invalid values returned 400. Peak temperature and minimum available RAM were 46.34 °C and 2,271 MiB on stock and 46.56 °C and 2,219 MiB in isolation.

Two private build attempts were retired before launch, one for JSON integer extraction at compile time and one for a printf type warning. The successful library SHA-256 was `3d6fdd57714b349cdb03f8a9e8ba32db54a09197a1447d0ae075a5b34f08ece9`. No production library, profile or model weight changed. After restoration we verified the boost hashes, loaded paths, lock release, closed test port and healthy chat.

## Reproduce

Use the [Jetson safety checks](../../AGENTS.md#run-jetson-experiments-safely) before each job. These examples assume the pinned runtime, a matching existing Ninja build, idle boost and **fresh** directories. Copy `build.py`, `client.py` and `run` into a private build directory under the runtime root. Copy `client.py` and `live` into a separate empty stock directory. Run in Bash from `~/qwen4`. Build while boost is sleeping.

```bash
umask 077
d=private-switch
export PATH="$HOME/bonsai/tools/bin:$PATH"
nohup bash -c '
    set -eu
    exec 9>>runs/lock
    flock -n 9
    test "$(./qwen4 status | tail -1)" = sleeping
    python3 -B tune/monitor.py "$1/build.csv" nice -n 16 python3 -B "$1/build.py"
    echo 0 > "$1/build.exit"
' bash "$d" >"$d/build.log" 2>&1 </dev/null &
```

Inspect the build exit, telemetry, warnings and library hash before continuing. The stock job guards the client only.

```bash
stock=private-stock
(cd "$stock" && sha256sum client.py live >frozen.sha256)
nohup bash "$stock/live" >"$stock/dispatch" 2>&1 </dev/null &
```

Wait for stock exit zero, inspect its records and repeat the idle checks. The isolated job pauses chat once and uses the existing restore trap.

```bash
sha256sum "$d"/{run,client.py,libllama-server-impl.so} round12/isolate tune/monitor.py >"$d/manifest"
nohup bash "$d/run" private-hot >private-hot.log 2>&1 </dev/null &
```

Verify exit zero, restored boost and chat health before continuing. Keep server logs on the board. Copy only `exit`, `rows.jsonl` and `guard.csv` from each output into private Mac subfolders named `stock` and `private`. Include `load` in the latter. From the Mac repository root, run `python3 -B -m quality.switch24.report /path/to/new-records.json --collect /path/to/subfolders-parent`. To replay the saved checks offline, run `python3 -B -m unittest discover -s quality/switch24`.
