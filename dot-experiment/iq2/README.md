# IQ2 down projections and sign lookup on SM87

## 2026-12-12 results

[T4](FUSED.md) keeps T3 and speeds up the fused IQ2_XXS projection by 18.2% on the device test. See the [down](qualification-t4.txt) and [fused](qualification-fused.txt) checks and the [whole-request results](../../results/2026-12-12/tune-04/summary.tsv).

**T3 cut IQ2_S down-projection time by 43.1% while retaining T2's gains on the two other IQ2 formats** on the Jetson Orin NX. The [T3 device check](qualification-t3.txt) found zero differing or nonfinite values across 1,048,576 dot products and 1,916,928 matrix outputs. The kernel timings exclude other layers, drafting, sampling and host overhead. They do not predict the change in generation speed.

| Four positions, eight routes | Upstream µs | T3 µs | Time change |
| --- | ---: | ---: | ---: |
| IQ2_XXS down | 592.67 | 366.90 | −38.1% |
| IQ2_XS down | 596.29 | 393.80 | −34.0% |
| IQ2_S down | 606.54 | 345.36 | −43.1% |

T3 built from 14:56:48 to 14:58:36 UTC+11 with a peak of 49.41 °C and at least 12,113 MiB available. Another low-priority compilation overlapped the end of the build and the 14:58:40–14:58:42 verification. The verification peaked at 47.78 °C.

The [T2 device check](qualification-t2.txt) found zero differing or nonfinite values across 1,048,576 dot products and 1,277,952 matrix outputs.

| Four positions, eight routes | Upstream µs | T2 µs | Time change |
| --- | ---: | ---: | ---: |
| IQ2_XXS down | 592.68 | 366.82 | −38.1% |
| IQ2_XS down | 596.09 | 393.60 | −34.0% |

The [T1 device check](qualification-t1.txt) found zero mismatches across 1,048,576 dot products and 163,840 matrix outputs. The sign table slowed both up projections. It accelerated both down projections, prompting a more selective test.

| Four positions, eight routes | Upstream µs | T1 µs | Time change |
| --- | ---: | ---: | ---: |
| IQ2_XXS up | 272.56 | 318.38 | +16.8% |
| IQ2_XXS fused gate and up | 535.88 | 596.61 | +11.3% |
| IQ2_XXS down | 592.84 | 482.98 | −18.5% |
| IQ2_XS down | 596.19 | 553.24 | −7.2% |

T2 compiled at low priority from 14:46:08 to 14:47:59 UTC+11 during separate exploratory inference trials. The monitor logged a peak of 50.28 °C and a minimum of 2,855 MiB available. T2 verification ran separately at 14:51:08–14:51:10 and peaked at 48.19 °C. The device retains the commands, thermal records and private libraries in `$HOME/qwen4/dot-experiment/iq2`.

## Variants

T1 changes only the IQ2_XXS and IQ2_XS MMVQ dot products. It uses the [private build driver](../build.py) against llama.cpp `1f48d0c2dfbd2677bfd728649b71ef49e93afa80`. IQ1_M keeps its original implementation. This lets a comparison isolate the effect of the IQ2 kernels on a mixed-quantization model.

T2 keeps the original kernels except for the non-fused, multi-token 512 → 2048 down projection with eight separate routes and the two IQ2 formats above. It combines the sign table with a [dedicated kernel](down.cuh). Each 512-element row has two 256-element blocks and consumes 16 lanes. Upstream executes two rows serially in lanes 0–15 with lanes 16–31 idle in the dot product. T2 puts the second row in lanes 16–31. The original first XOR reduction against an idle lane is an addition of zero. T2 adds that zero directly, keeps the XOR offsets 8, 4, 2, 1 in order and preserves the writer lane within each row. A T2 versus upstream comparison measures both changes together.

T3 extends the same half-warp layout to IQ2_S under the same shape checks. IQ2_S keeps the original `vec_dot_iq2_s_q8_1` because its sign encoding differs. The IQ2_S comparison isolates the scheduling change, including the specialized indexing and reduction. The T2 paths for IQ2_XXS and IQ2_XS stay in use.

The current driver regenerated `mmvq.cu`, `packed.cuh` and `probe.cuh` byte for byte for all three archived builds. The test harness gained the additional IQ2_S cases for T3.

## Why the signed bytes agree

Each eight-weight group uses a seven-bit sign index with an even parity bit. A 1 KiB table stores 128 expanded masks as two words each. The code computes `(word ^ mask) + (mask & 0x01010101u)`. Each selected byte contains a nonzero positive magnitude, so its complement plus one fits in that byte. This preserves the signed bytes consumed by DP4A, with no change to accumulation or scaling. The build checks the rule against all 98,304 index and sign pairs in the pinned CPU tables. Extra table loads may offset savings from fewer arithmetic instructions.

## Reproduce on the Jetson

Use an idle test window with the original Ninja objects, the parent driver, and the thermal monitor installed. Pick a fresh run name. The build checks for more than 2.8 GiB available. Both stages use the monitor's temperature and memory limits.

```sh
cd ~/qwen4/dot-experiment/iq2
export PATH="${QWEN4_VENV:-$HOME/qwen4/.venv}/bin:/usr/local/cuda/bin:$PATH"
export LD_LIBRARY_PATH="/usr/local/cuda/lib64:${LD_LIBRARY_PATH:-}"
py=${QWEN4_VENV:-$HOME/qwen4/.venv}/bin/python
guard=$HOME/qwen4/tune/monitor.py
run=t1_rebuild
variant=""
# For T2 set run=t2_rebuild and variant=--down instead.
# For T3 set run=t3_rebuild and variant=--all-down instead.
"$py" -B "$guard" "build-$run.csv" nice -n 16 "$py" -B build_iq2.py build "$run" $variant &&
"$py" -B "$guard" "verify-$run.csv" nice -n 16 "$py" -B build_iq2.py verify "$run"
```

No model or service starts. The driver recompiles the private copy of `mmvq.cu`, relinks existing objects, then builds a separate test executable. Successful verification creates `qualification.txt` and the private `libggml-cuda.so.1` symlink. For an isolated inference test, prepend the run directory to `LD_LIBRARY_PATH` for that process only. Check the running process maps for the intended `candidate.so`. Omit the prefix to restore stock dispatch.

## What the device test measures

The probe checks 524,288 individual dot products for each of IQ2_XXS and IQ2_XS using every sign and grid combination in each lane. T1 compares all 163,840 outputs across four matrix workloads using the original MoE kernel body. T2 tests both down projections and adds checks at all multi-token lengths 2–8 with padded inputs, strided expert indices, repeated routes and skipped routes. T3 adds those matrix checks for IQ2_S, whose unchanged dot requires no separate comparison. Each comparison requires finite, bitwise-identical float outputs.

Each workload uses four verification positions, eight routes per position and 32 distinct expert IDs. The 2048 → 512 projections use shared activations per position. The 512 → 2048 down projections use separate activations per route. The timing probe alternates upstream and lookup order, discards two warmup pairs and records ten paired CUDA event measurements of eight launches each. Reported ratios divide the two medians. Real prompts may reuse experts, use different verification lengths or take other dispatch paths. Only a full inference trial can measure the change in tokens per second.
