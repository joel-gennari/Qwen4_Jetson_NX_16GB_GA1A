# Gated delta network replay · development probe

The [T7 generation trace](../../jetson/round8/README.md) spent 5.04% of summed kernel durations in this operation. The 1,117 calls used 32 heads, one sequence and eight column tiles per head. Each 128-thread block used 108 registers per thread. Test whether placing consecutive blocks on adjacent state columns of the same head improves locality. Separately test whether asking the compiler to fit five blocks per SM hides more memory latency. Compare each variant with the unmodified pinned kernel. No change to reduction order, precision, clocks, model or loaded libraries.

Require finite bitwise agreement on attention, recurrent state and saved inputs with one through four tokens, replay lengths zero through four and both state retention choices. For timing use four new tokens, replay zero, two or four and keep the replayed state. These synthetic inputs exercise the traced specialization. The trace does not reveal the distribution of replay counts. Require at least 1% lower median for **each** timed shape across 18 rotating triplets after three warmups before considering a model test. No inference speed claim from this probe. Roll back by ending the standalone process. Leave T7 selected.

## Device results · 12 December 2026

Both variants matched across all 40 combinations, including pending outputs and state. [Measured medians](../../results/2026-12-12/lab-11/gdn.txt) use CUDA events over 32 launches per sample.

| Replayed tokens | T7 µs | Adjacent columns µs | Five-block limit µs | Five-block time reduction |
| ---: | ---: | ---: | ---: | ---: |
| 0 | 116.194 | 127.496 | 107.562 | 7.43% |
| 2 | 130.635 | 142.524 | 118.344 | 9.41% |
| 4 | 147.700 | 159.536 | 134.164 | 9.16% |

Reject changing the grid order. Requesting a minimum of five resident blocks in the CUDA launch bounds lowered the compiled register count from 108 to 89 per thread with zero local bytes reported. This describes a compiler constraint. Actual occupancy was not measured. Only that variant advanced to the [model comparison](../../jetson/round11/TRIAL.md). The guard recorded a [44.94 °C peak and 12,986 MiB minimum available](../../results/2026-12-12/lab-11/gdn.csv). The first build could not link the assertion handler used by the fast division helper. The second linked the pinned ggml base library.

## Reproduction

Follow the [Jetson checks](../../AGENTS.md#run-jetson-experiments-safely), stop idle chat and use a fresh folder directly under `dot-experiment` in the runtime. Copy this directory's source files there. The example uses `replay2`. Require the T7 benchmark compiler command, pinned upstream tree and matching SM87 build with compile commands. Run stages separately, inspecting exit, logs and guard readings after each. The final link requires a separately qualified [shared selector build](../round11/README.md) in `dot-experiment/round11/t11`.

```sh
umask 077
export PATH="/usr/local/cuda/bin:$PATH"
export LD_LIBRARY_PATH="/usr/local/cuda/lib64:${LD_LIBRARY_PATH:-}"
d=dot-experiment/replay2
nohup python3 -B tune/monitor.py "$d/build.csv" nice -n 18 python3 -B "$d/build.py" >"$d/build.log" 2>&1 </dev/null &
# After Ready
nohup python3 -B tune/monitor.py "$d/probe.csv" nice -n 18 "$d/bench/probe" >"$d/probe.txt" 2>"$d/probe.log" </dev/null &
# After complete
python3 -B "$d/score.py" "$d/probe.txt"
nohup python3 -B tune/monitor.py "$d/link.csv" nice -n 18 python3 -B "$d/link.py" "$d/probe.txt" >"$d/link.log" 2>&1 </dev/null &
# After successful link
(cd "$d/combined" && sha256sum -c qualification.txt)
```

[The isolated builder](link.py) replaces one object in the private shared selector link. Dispatch is restricted to the 128-wide replay path with the fused prologue, 32 heads, one sequence, at most four new and four pending tokens, four warps, saved inputs and retention of replayed state. The original kernel handles other cases. Generated sources and libraries stay on the device.
