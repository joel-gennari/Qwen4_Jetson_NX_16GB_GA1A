# T6 down-projection arithmetic · 2026-12-12

**On the Orin NX, sign expansion in registers saved 27.5% on the four-token IQ2_XXS down projection and 15.5% on IQ2_XS.** The candidate retains T5's IQ2_S implementation because the proposed replacement took 4.1% longer. This is a device microbenchmark on synthetic inputs. Whole-request speed depends on the proportion of time spent on these operations and the active drafting path.

| 512 → 2048, eight routes | T5 µs | Arithmetic µs | Time change | T6 decision |
| --- | ---: | ---: | ---: | --- |
| IQ2_XXS | 366.792 | 266.094 | −27.45% | Use arithmetic |
| IQ2_XS | 393.778 | 332.778 | −15.49% | Use arithmetic |
| IQ2_S | 345.348 | 359.600 | +4.13% | Keep T5 |

The [earlier T2 trace](../../results/2026-12-12/tune-04/trace/operators.tsv) had 3.41% and 10.78% of summed kernel durations in the two selected shapes. Applying these reductions to that mix implies about 2.6% less total GPU kernel time. That trace predates T5. Its workload and denominator differ from a current chat request.

## What changed

[driver.py](driver.py) reuses T4's fused IQ2_XXS sign arithmetic in the half-warp down kernel and applies the same strategy to IQ2_XS. Each seven-bit sign index is completed with its eighth parity bit. Each four-bit group is expanded to one low bit per byte with a multiply and mask. A second multiply turns those flags into full-byte masks. XOR, then addition of the flags, negates the selected magnitudes. This preserves the original signed bytes for the integer dot product. Scaling and floating-point reduction order are unchanged. The scheme avoids the sign table read. It still reads the original magnitude table. [check.py](check.py) confirmed all [98,304 signed groups](check.txt) in the two selected formats against an independent byte-level calculation.

[link.py](link.py) retains the old path for any format with less than a 1% gain, leaving the T4 fused gate path and T5 Q4_K projection unchanged. The dispatcher still requires a non-fused 512 → 2048 multi-token projection with eight channels on each side and no shared up path. No weights were changed. The [build hashes](qualification.txt) distinguish the three-format experiment header from the two-format candidate.

## Checks and timings

The [raw measurements](run.txt) adapt the [earlier device fixture](../iq2/parity.cu). All 1,048,576 independent 32-weight dot comparisons for IQ2_XXS and IQ2_XS matched the pinned upstream code. On three formats, 65,536 outputs each with four positions matched T5, and 573,440 outputs each across two through eight positions matched the original upstream kernel, including padded activation strides, repeated and skipped routes. Total 1,916,928 matrix outputs across the three candidates. Parity checks reject nonfinite values and require identical float bits. These checks isolate the operation. Check model outputs and loaded file paths separately before using this backend.

Per-format medians use ten alternating order pairs after two warm-ups, eight CUDA launches per timing. The [probe](run.csv) ran from 15:59:51 to 15:59:52 UTC+11 while the model server was idle. The highest sampled temperature was 45.812 °C, the minimum available memory 2,021 MiB. One-second samples cannot capture every transient. The [probe build](compile.csv) emitted unused-variable warnings for the original fixture's fusion and divider constants. They are unused when both timed paths use the half-warp launch.

## Reproduction

Use the same pinned Jetson installation with [T4](../iq2/FUSED.md) and [T5](../next/README.md) source, commands and objects retained. Work in a fresh directory below dot-experiment. Copy the Python files and launch wrapper alone. Set aside an idle GPU for the run step. Each wrapper call is a separate detached stage. Wait for completion and inspect its outputs before starting the next one.

```sh
nohup ./launch compile python -B driver.py compile >compile.log 2>&1 </dev/null &
# Require ready. Check at least 1900 MiB available before the device probe.
nohup ./launch run ./bench/probe >run.log 2>&1 </dev/null &
# Inspect all parity and timing rows.
nohup ./launch check python -B check.py >check.log 2>&1 </dev/null &
# Verify both signed group counts. Start with at least 2100 MiB available.
nohup ./launch backend python -B link.py >backend.log 2>&1 </dev/null &
```

The [launcher](launch) places each stage under the [thermal and memory guard](../../jetson/tune/monitor.py) with nice 18. Scripts expect the same upstream revision and exact T5 object. Requalify new toolchains, objects and formats before changing any digest. The only override is the private library at t6/libggml-cuda.so.1. All generated source, object files, commands and logs are retained on the Jetson under $HOME/qwen4/dot-experiment/round6/.

## Build observations

The [backend compilation](backend.csv) ran from 16:00:12 to 16:01:50 UTC+11 alongside an isolated 1,024-batch long-prompt trial. Peak sampled temperature was 50.562 °C and the lowest available RAM reading was 1,381 MiB. Although neither guard tripped, compile on an otherwise idle device in future to avoid this narrow margin. The loader path is $HOME/qwen4/dot-experiment/round6/t6. Keep [T5](../next/README.md) as a separate rollback option.
