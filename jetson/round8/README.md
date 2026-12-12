# T7 generation trace and Q4_K experiment

The previous GPU profile covered an older runtime. This [new trace](../../results/2026-12-12/lab-08/operators.tsv) samples three seconds of generation on an isolated 32K boost server after a 27-second delay. The server was already generating before capture. The profiler terminated the synthetic request on purpose. No output from this run was graded or used for throughput.

| Kernel | Calls | Share of summed kernel durations |
| --- | ---: | ---: |
| mul_mat_vec_q_moe, all variants | 1,489 | 23.87% |
| single2048, Q4_K | 1,118 | 15.02% |
| t7_down | 1,148 | 12.55% |
| mul_mat_vec_q | 5,955 | 10.58% |

The first row includes two specializations. The IQ2_XXS fused operation accounts for 17.99% and the other variant for 5.89%. These percentages exclude CPU time. They describe a short slice of one request. The trace does not establish the time saved by a proposed change.

## Removing a synchronization point

The [single2048 kernel](../../dot-experiment/next/single.cuh) stages 16 rows in shared memory and then reuses part of it for sums from three warps. That reuse needs a block-wide barrier before the warps write their results. [The candidate](scratch.py) places those sums in 1,536 extra bytes after the weight tile. This removes one barrier while keeping the final synchronization and floating-point addition order intact. The extra memory may limit scheduling.

Require finite, bit-identical output against mode 4 of the deployed kernel across all 1,697,792 floats. Compare four columns at each of the three row counts after four warmup pairs, alternating the launch order across 16 timed pairs. Require at least 1% lower median duration on **every** shape before considering a separate inference trial. A kernel result alone cannot qualify a production change. The standalone probe loads no weights and writes no serving libraries.

## Device result · 2026-12-12

All 1,697,792 output values matched bit for bit. The largest median reduction was 0.212%. No shape met the 1% threshold. Retain the existing kernel. No inference speed gain is claimed.

| Rows | Baseline µs | Separate scratch µs | Reduction |
| ---: | ---: | ---: | ---: |
| 12,288 | 184.936 | 184.818 | 0.064% |
| 65,536 | 939.016 | 939.096 | −0.009% |
| 248,320 | 3,864.112 | 3,855.920 | 0.212% |

[Rotation times](../../results/2026-12-12/lab-08/scratch.txt) · [Scoring script](score.py). The guard recorded a 46.41 °C peak and 12,997 MiB minimum available during the standalone probe. The earlier isolated model trace reached 46.97 °C and 2,106 MiB minimum available.

## Repeating the experiment

Use the [preflight procedure](../../AGENTS.md) with the matching private installation. Check the saved profile, other workloads, active libraries, temperature, available memory and disk. Copy this directory to a fresh folder directly under the Jetson runtime root. Use an unused name for every destination. Stop only idle chat and restore its previous state after the experiment. Example commands assume the folder is named `round8`. Run them one at a time from the Jetson runtime root.

```sh
umask 077
export PATH="/usr/local/cuda/bin:$PATH"
export LD_LIBRARY_PATH="/usr/local/cuda/lib64:${LD_LIBRARY_PATH:-}"
nohup python3 -B tune/monitor.py round8/profile.csv bash round8/profile trace-fresh >round8/profile.log 2>&1 </dev/null &
# Check the trace covers generation, loaded libraries and sample limits.
nohup python3 -B tune/monitor.py round8/build.csv nice -n 18 python3 -B round8/scratch.py round8/bench >round8/build.log 2>&1 </dev/null &
# Inspect compilation and wait for Ready.
nohup python3 -B tune/monitor.py round8/probe.csv round8/bench/probe >round8/probe.txt 2>&1 </dev/null &
# Check process exit and telemetry first.
python3 -B round8/score.py round8/probe.txt
```

The builder checks the pinned upstream commit, benchmark source, header and local generated base header. It reuses the private T5 compile arguments. Keep the Nsight database, build files, process logs and command paths local.
