# Q4_K weight staging for SM87

The [round eight trace](../../jetson/round8/README.md) spent 15.02% of summed kernel durations in the [T5 single-pass projection](../next/README.md). Removing one barrier saved at most 0.212%. This probe keeps the barriers, arithmetic and cross-warp reduction order unchanged.

**Hypothesis.** T5 computes a row and offset from a 72-chunk index on each of nine asynchronous copy steps. Grouping eight adjacent lanes per row gives each group a fixed row and nine consecutive 128-byte stripes. This may reduce address arithmetic and live register count. Each block still moves 16 complete rows of 1,152 bytes. The [kernel](stripe.cuh) uses the same shared-memory layout as T5 mode 4 at pitch 1,184. A second variant reduces pitch to 1,168. Two others keep 1,184 and ask the compiler to allow three or four resident blocks per SM instead of two. Launch bounds alone cannot establish measured occupancy.

**Decision.** Check finite bitwise parity against T5 on 1,697,792 floats per variant, with 1–8 columns at 12,288 rows and four columns at 65,536 and 248,320 rows. Use the [T5 synthetic inputs](../next/probe.cu). For four columns, use five warmup rotations and 20 measured rotations per shape. Reverse direction every five measured rotations. Average CUDA event times over eight launches on the smallest shape or two launches on larger shapes. Require at least 1% lower median time than T5 on every shape for a variant to advance to a separate model comparison. Check output parity, routes, sustained coding, editing and memory before any promotion. End the standalone process to roll back. No weights or serving libraries are modified.

## Reproduction

Run `python3 -B -m unittest discover -s dot-experiment/verify12` locally. Follow the [preflight and restoration procedure](../../AGENTS.md#run-jetson-experiments-safely) on the pinned installation. Copy build.py, stripe.cuh and score.py into a new private directory under dot-experiment. From the Jetson runtime root, run each stage separately with no other workloads. Change the example directory name for every repeat.

```sh
umask 077
export PATH="/usr/local/cuda/bin:$PATH"
export LD_LIBRARY_PATH="/usr/local/cuda/lib64:${LD_LIBRARY_PATH:-}"
d=dot-experiment/verify12
nohup python3 -B tune/monitor.py "$d/build.csv" nice -n 18 python3 -B "$d/build.py" >"$d/build.log" 2>&1 </dev/null &
# Wait for successful exit and Ready. Check compiler resources and telemetry.
nohup python3 -B tune/monitor.py "$d/probe.csv" nice -n 18 "$d/bench/probe" >"$d/probe.txt" 2>"$d/probe.log" </dev/null &
# Require successful exit, complete, an empty error log and acceptable telemetry.
python3 -B "$d/score.py" "$d/probe.txt"
```

## Optional isolated model build

Only after successful probe and guard review, copy [link.py](link.py) to the same private directory. The linker chooses the qualifying variant with the largest minimum percentage improvement across the three shapes. It checks the pinned revision, probe and candidate sources, original T5 source and [T11 shared selector](../round11/README.md) object. Only the tested four-column dispatch changes. Other column counts and all other shapes retain their original paths.

```sh
nohup python3 -B tune/monitor.py "$d/link.csv" nice -n 18 python3 -B "$d/link.py" "$d/probe.txt" >"$d/link.log" 2>&1 </dev/null &
# Wait for successful exit and check the guard samples.
(cd "$d/t12" && sha256sum -c qualification.txt)
```

For a separate combination test only after the [down projection probe](../down12/README.md) independently qualifies, add `--down dot-experiment/down12/t12` to the linker command and use fresh log and CSV destinations. This verifies the four-file down build receipt before selecting its mmvq object and writes to `combined` instead of `t12`. Verify its qualification file before any inference test. Keep both libraries private and confirm actual dispatch separately.

## Device decision · 12 December 2026

[All four versions](../../results/2026-12-12/lab-12/verify12/probe.txt) matched T5 bitwise. The three-block version saved 1.79%, 0.42% and 4.63% in ascending row order. No variant saved 1% on the middle shape, so none progressed. A future large-only trial should freeze a 248,320-row dispatch restriction and use fresh measurements.
