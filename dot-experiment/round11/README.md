# Fused IQ2_XXS on Orin NX · 12 December 2026

The fused gate and up projection occupied 17.99% of summed kernel durations in the [T7 generation trace](../../jetson/round8/README.md). A lower median here warrants an inference trial only. A standalone timing cannot predict a token rate.

## Hypothesis and decision rule

Compare [T7 lookup selectors](../round7/README.md) to two variants of the [same fused projection](fused.cuh) on synthetic weights. The fixed variant specializes the shape and SwiGLU path. At 2,048 inputs, each lane visits exactly two 32-weight groups per row. Remove unused bias, channel, shared-expert and alternate activation paths, keeping the loop rolled and the original accumulation and warp reductions. The shared variant additionally stages all 256 magnitude selectors and 128 sign selectors in 1,536 bytes of block-local memory before any skipped expert exits. This may reduce scattered reads, at the cost of copying the tables and synchronizing each block. Compare register counts, shared bytes and thread-local bytes as well as times. No cross-position weight reuse is assumed. Distinct routed experts need different weights.

The [probe](probe.inc) checks both candidates against T7 mode 2 on two, three and four positions with eight routes and 512 output rows. Check distinct IDs and a separate padded layout with repeated and negative IDs, a nine-element ID stride and double input stride. Require finite, bit-identical results across **147,456 comparisons** before timing. Use dense distinct IDs for timing, seed 121227, CUDA events over eight launches, three warmup rotations and 18 measured rotations per position count. Each variant gets six turns in each timing slot. The [scorer](score.py) requires at least 1% lower median time than T7 on **every** position count before considering that candidate for inference. Qualify routing, answer parity, editing, memory and sustained speed separately before promotion. End the standalone process to roll back. It loads no model and replaces no libraries.

## Reproduction

Run `python3 -B -m unittest discover -s dot-experiment/round11` on the Mac first. Use the [preflight and recovery checks](../../AGENTS.md#run-jetson-experiments-safely). Keep the Jetson idle. Copy the four files `build.py`, `fused.cuh`, `probe.inc` and `score.py` to an unused directory under the Jetson runtime's `dot-experiment`. The [builder](build.py) checks the upstream revision and three T7 input digests, then reuses the local T7 probe compiler flags. Keep all generated sources, paths, logs and binaries private.

Run each stage separately from the runtime root. Substitute your unused directory name. Inspect completion, exit status and guard telemetry before continuing.

```sh
umask 077
export PATH="/usr/local/cuda/bin:$PATH"
export LD_LIBRARY_PATH="/usr/local/cuda/lib64:${LD_LIBRARY_PATH:-}"
d=dot-experiment/round11
nohup python3 -B tune/monitor.py "$d/build.csv" nice -n 18 python3 -B "$d/build.py" >"$d/build.log" 2>&1 </dev/null &
# Require Ready before the probe.
nohup python3 -B tune/monitor.py "$d/probe.csv" "$d/bench/probe" >"$d/probe.txt" 2>"$d/probe.log" </dev/null &
# Require complete, an empty error log and successful exit.
python3 -B "$d/score.py" "$d/probe.txt"
```

## Device result

The [device measurements](../../results/2026-12-12/lab-11/iq.txt) passed all 147,456 bit comparisons. Both variants cleared the 1% criterion in all three cases. The shared version won each comparison. T7 used 63 registers per thread, fixed 80 and shared 61. Each reported zero local bytes. The probe build reached 44.0 °C with at least 12,695 MiB available. The probe reached 43.91 °C with at least 12,990 MiB available.

| Positions | T7 µs | Fixed µs | Shared µs | Reduction for shared vs T7 |
| ---: | ---: | ---: | ---: | ---: |
| 2 | 204.300 | 196.596 | 194.442 | 4.825% |
| 3 | 304.386 | 290.044 | 281.110 | 7.647% |
| 4 | 396.196 | 382.158 | 367.744 | 7.181% |

## Isolated backend

Copy [link.py](link.py) to the same directory as the qualified probe. It checks the timing and parity records, pinned T7 sources and the candidate kernel against the source used in the probe. The shared selector implementation replaces just the T7 specialization for 2–4 positions, 32 lanes, IQ2_XXS, 2,048 → 512, eight routes and one activation channel with a SwiGLU gate, no bias or shared expert. All other dispatch stays on T7. Run from the runtime root with the same environment and guard.

```sh
nohup python3 -B tune/monitor.py "$d/backend.csv" nice -n 18 python3 -B "$d/link.py" "$d/probe.txt" >"$d/backend.log" 2>&1 </dev/null &
# After successful exit and guard review
(cd "$d/t11" && sha256sum -c qualification.txt)
```

Use the fresh `t11` directory only for an isolated process. Verify the loaded library, exact routes and outputs before comparing sustained generation. End that process and restore the original server to roll back. Keep the T7 build and profile intact.
