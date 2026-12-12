# T5 single-pass Q4_K projection for Orin NX

## Device experiment · 2026-12-12

**The selected kernel reduced the median time for each of three four-column matrix operations by 16.6–17.0%.** This is a synthetic operation-level comparison. The [32K comparison](../../results/2026-12-12/context-05/summary.tsv) measured 41.12 → 41.88 tokens/s median new-code throughput with the same eight answers.

| Q4_K rows | Pinned kernel µs | T5 µs | Reduction | Traced kernel time |
| ---: | ---: | ---: | ---: | ---: |
| 12,288 | 222.088 | 185.296 | 16.57% | 8.216% |
| 65,536 | 1,131.024 | 939.664 | 16.92% | 1.499% |
| 248,320 | 4,628.640 | 3,843.520 | 16.96% | 5.644% |

The [earlier T2 trace](../../results/2026-12-12/tune-04/trace/operators.tsv) came from a three-second group_paths generation slice. [Grouping launch sizes](trace.py) gives [15.36% of summed GPU durations](trace.txt) in these row counts. Applying the median reductions to that trace gives about 2.6% less GPU time if every call qualifies. The trace did not record every launch argument. Its denominator also predates T4. The actual wall-time gain could differ.

## Implementation and checks

In a 2,048-wide Q4_K projection, each of four warps handles exactly two 256-element quantization blocks per row. Upstream reserves a two-stage ring even though there is only one iteration. [single.cuh](single.cuh) stages the 16 rows once. Variant 4 cooperatively copies contiguous global chunks with 32 padding bytes between shared rows. Dynamic shared memory falls from 36,864 to 18,944 bytes. The dot products, tensor-core instructions and cross-warp summation order are unchanged. The 16-row tile is complete for all three shapes. Smaller numbers of activation columns use the original padded layout with bounded stores.

[Device checks](probe.cu) compared 1–8 columns at 12,288 rows and four columns at both larger sizes. All six variants matched the pinned upstream kernel bit for bit on all 1,697,792 output floats per variant and every result was finite. The fixture repeats 4,096 randomized rows to fill the physical matrices and uses synthetic activation fragments. The thermal guard around the idle-server device probe sampled a [48.0 °C peak and 2,284 MiB minimum available](run.csv).

[run.txt](run.txt) records rows, reference and modes 0 to 5 in microseconds. [report.py](report.py) takes the median of seven timed rotations after warmup, each with eight launches for the smallest shape and two for larger shapes. Modes 0 and 1 preserve warp-local copying with 288 and 304-byte pitches. Modes 2–4 copy cooperatively with 1,152, 1,168 and 1,184-byte pitches. Mode 5 bypasses staging and lost on every shape. Mode 0 slightly edged mode 4 for 248,320 rows, but mode 4 won the other two and avoided per-size tuning.

T5 links [T4](../iq2/FUSED.md) unchanged with one additional replacement object. The dispatcher checks SM87, 32 lanes, Q4_K constant weights, 16-byte alignment, a contiguous 1,152-byte row, one column group, one tile, no IDs or FP4, no batching, one of the three measured sizes, 2,048 inputs and up to eight activation columns. Other shapes retain the existing implementation. Requalify both the eligibility conditions and reference arithmetic before porting to another backend or model.

## Reproduction

From a fresh source directory at $HOME/qwen4/dot-experiment/next on the pinned installation, keep T4 compiled and retain its command record. Copy the code and launcher only. The guard opens CSV files exclusively. Do not overwrite a previous test. Check available RAM before each command. Use the existing Jetson Python environment and keep the GPU idle for the probe. Launch each step separately and wait for completion before the next one.

```sh
nohup ./launch compile python -B build.py >compile.log 2>&1 </dev/null &
# Wait for ready. Confirm at least 2.2 GiB available and an idle GPU.
nohup ./launch run ./bench/probe >run.log 2>&1 </dev/null &
# Confirm all three parity messages and seven timing rows per shape.
nohup ./launch backend python -B build.py backend >backend.log 2>&1 </dev/null &
```

The [driver](build.py) checks the pinned commit and T4 hash. It creates private bench/ and t5/ directories and uses the original Ninja flags. The final library is t5/libggml-cuda.so.1. Validate the candidate hash and use only a private LD_LIBRARY_PATH override for inference. Retain the original T4 path for rollback.

## Build record

The [probe compilation](compile.csv) ran 15:22:33–15:22:43 UTC+11. The short GPU measurement ran 15:23:12–15:23:14 with the separate context server idle. The [backend compilation](backend.csv) ran 15:23:52–15:24:36 at nice 18 during the parent context experiment. Peak sampled temperature during that build was 50.687 °C with at least 2,290 MiB available. Each job used the one-second [monitor](../../jetson/tune/monitor.py) with the 75 °C and 1,200 MiB thresholds. The model server and system libraries were left untouched.

[Build hashes](qualification.txt) cover the single-pass header, generated source, T4 object and resulting T5 backend. For the initial bench the header digest was checked against the Mac copy and written to bench/kernel.sha256 between the probe and backend builds. The final driver records it during the initial compilation. The generated source and commands are on the Jetson in $HOME/qwen4/dot-experiment/next/t5/. The driver expects the pinned T4 library digest. If upgrading, independently qualify the new shapes, recompile both baseline and candidate, and require an inference comparison before updating the selected digest. Synthetic speedups alone cannot establish a chat gain.
