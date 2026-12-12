# IQ2 down projections on SM87 · 12 December 2026

**Hypothesis.** One block per group of sixteen adjacent rows of the same expert could improve weight locality and spread table staging over more threads. Compare three alternatives to [T7](../round7/README.md) on the 512 → 2,048 down projections for IQ2_XS and IQ2_S. The [trace](../../jetson/round8/README.md) attributed 12.55% of summed kernel time to T7 down kernels.

| Mode | Block layout | Sign selectors | Magnitude selectors |
| --- | --- | --- | --- |
| 0 · T7 | Two rows, 2–4 positions | Arithmetic | Device table |
| 1 · grouped | Sixteen rows, one position | Arithmetic | Device table |
| 2 · signs | Same as grouped | Shared table | Device table |
| 3 · both | Same as grouped | Shared table | Shared table |

The [builder](build.py) verifies the pinned revision and T7 input digests and preserves T7 scale arithmetic. The [kernel](down.cuh) uses one half-warp per row and one warp per pair of rows. Each block has eight warps, all using the same route and token. All threads cooperate before any skipped expert is handled. Mode 2 stages 512 / 1,024 bytes per block for XS / S. Mode 3 stages 2,560 / 5,120 bytes.

**Decision.** Before timing, require finite bitwise parity for every [probe](probe.inc) output. Cover 2–4 positions, eight routes, dense distinct IDs and a second layout with repeated and negative IDs, nine-element ID stride and double activation stride. This gives 1,769,472 comparisons across both formats and all candidates. Time dense IDs only, seed 121227. Use CUDA events over eight launches per sample, four warmup rotations then twenty measured rotations per shape. Compare per-launch medians. The [scorer](score.py) requires a reduction of at least 1% versus T7 at **all three position counts** for each format separately. Keep T7 if none qualify. A kernel gain requires a separate inference trial before deployment. End the standalone process to roll back. No model, weights or serving libraries are modified.

## Reproduction

Run `python3 -B -m unittest discover -s dot-experiment/down12` locally. Follow [preflight and recovery](../../AGENTS.md#run-jetson-experiments-safely). With idle chat paused, copy build.py, down.cuh, probe.inc and score.py to a new directory directly under the runtime's dot-experiment alongside the original round7/bench. On the Jetson from the runtime root use a fresh directory name below. Launch each stage separately. Check exit status, errors and telemetry before the next stage.

```sh
umask 077
export PATH="/usr/local/cuda/bin:$PATH"
export LD_LIBRARY_PATH="/usr/local/cuda/lib64:${LD_LIBRARY_PATH:-}"
d=dot-experiment/down12
nohup python3 -B tune/monitor.py "$d/build.csv" nice -n 18 python3 -B "$d/build.py" >"$d/build.log" 2>&1 </dev/null &
# Require Ready and exit zero before running the probe.
nohup python3 -B tune/monitor.py "$d/probe.csv" "$d/bench/probe" >"$d/probe.txt" 2>"$d/probe.log" </dev/null &
# Require complete, no errors and exit zero.
python3 -B "$d/score.py" "$d/probe.txt"
```

Keep generated sources, commands, binaries and build logs private. Verify restoration of the original server, profile and SSH.

## Optional model comparison

[link.py](link.py) chooses the qualifying variant with the lowest sum of the three median durations per format. A format with no passing variant stays on T7. The builder refuses to run if neither format qualifies. The base is the [shared-selector T11 library](../../results/2026-12-12/lab-11/shared.sha256). The generated code preserves T11 routing outside the qualified non-fused IQ2 down call. Each selected mode uses the same launch dimensions as the probe.

Copy link.py to the same fresh directory after checking probe completion and telemetry. With the same environment and isolation, run the following stages separately.

```sh
nohup python3 -B tune/monitor.py "$d/link.csv" nice -n 18 python3 -B "$d/link.py" "$d/probe.txt" >"$d/link.log" 2>&1 </dev/null &
# After exit zero, review the build log and guard readings.
(cd "$d/t12" && sha256sum -c qualification.txt)
```

The private build emits `t12/libggml-cuda.so.1` and an object receipt for a separate stacked comparison. Verify actual dispatch, routes, replies, editing, memory and sustained throughput against the same shared-selector control before considering any change to serving.

## Device decision

[All comparisons matched](../../results/2026-12-12/lab-12/down12/probe.txt). Grouping without staging reduced two-position time 10.01% for XS and 10.43% for S, but increased times by 1.41–2.74% at three and four positions. Both staging approaches were slower at every shape. No qualifying build. Keep T7 and evaluate smaller groups with a separate test per shape.
