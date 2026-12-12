# T7 packed byte selectors on Orin NX · 2026-12-12

**The fastest candidates cut three eligible kernel times by 9.4–13.9% against T6.** The other operation stayed on T6. These are four-position device measurements on synthetic matrices. A production speed estimate also needs a routed model test including drafting, memory traffic and host overhead.

| Projection | T6 µs | Arithmetic selectors µs | Lookup selectors µs | Selected | Change |
| --- | ---: | ---: | ---: | --- | ---: |
| IQ2_XXS fused gate and up | 438.598 | 476.670 | 396.306 | Lookup | −9.64% |
| IQ2_XXS down | 266.340 | 302.916 | 280.630 | T6 | 0.00% |
| IQ2_XS down | 332.466 | 286.390 | 299.694 | Arithmetic | −13.86% |
| IQ2_S down | 345.366 | 312.900 | 356.378 | Arithmetic | −9.40% |

The [old trace](../../results/2026-12-12/tune-04/trace/operators.tsv) showed the fused IQ2_XXS operation at 20.66% of summed GPU kernel durations. Two down paths accounted for 10.78% and 5.85%. T4 and T6 already sped up some of these shapes, and the trace did not capture every argument. Extrapolating from those percentages would overstate precision.

## Implementation

The three IQ2 codebooks contain only the unsigned magnitudes 8, 25 and 43. The [driver](driver.py) converts each group of eight magnitudes into eight four-bit selectors in one 32-bit word. Bit 2 of each selector chooses the positive or negative byte bank. Two CUDA byte permutations select four signed values each for DP4A. Existing scale arithmetic, accumulation and floating-point reduction order remain unchanged. No new weight file, model re-quantization, storage cache or persistent process is required.

One variant uses a sign-mask lookup table. The other expands signs by multiplying each group of three bits by 0x924 and placing the fourth bit separately. The first attempt multiplied all four bits together. The CPU sweep caught a carry on sign pattern 9 before compilation. The revised version passed all 32,768 IQ2_XXS, 65,536 IQ2_XS and 262,144 IQ2_S codebook and sign pairs, each covering eight bytes. [Failure and hashes](probe.txt), [first attempt](compile.csv) and [revised compilation](compile2.csv). Both v1.py and driver.py remain on the Jetson.

[Device checks](probe.inc) compared T6 to both alternatives, **958,464 outputs checked with zero differing or nonfinite values**. This includes 73,728 fused results and 294,912 per down type across both alternatives together. The four-position test uses 32 distinct routed experts. Two and three positions exercise repeated and skipped experts, padded input strides and a non-dense ID stride. The fixture fixes seed 121227. Timing uses CUDA events over eight launches per sample, three warmup rotations and twelve measured rotations per operation. The [raw rows](run.txt) give T6, arithmetic and lookup times in microseconds. [Scoring](report.py) requires full checks, finite positive timings, all rows and a reduction exceeding 1% before replacing any operation.

[Dispatch](link.py) is limited to 32 lanes, two through four simultaneous positions and eight routes. The fused path requires IQ2_XXS, 2,048 → 512, one activation channel, SwiGLU, no shared up and no bias. The 512 → 2,048 down projections require eight activation channels, IQ2_XS or IQ2_S and the existing T6 non-fusion checks. All other shapes retain T6 behavior. These tests exercise the dot functions and kernel family. Verify library loading, actual dispatch and whole answers separately on each deployment.

## Reproduction

Use the same pinned source, SM87 toolchain, [T4](../iq2/FUSED.md), T5 and [T6](../round6/README.md) generated files. Copy driver.py, link.py, report.py, probe.inc and launch to a fresh directory alongside round6 in the Jetson project. Remain in this directory and run the commands separately, checking each stage before proceeding. Leave the GPU idle for measurement and avoid running other memory-intensive work during compilation. Python assertions must be enabled.

```sh
nohup ./launch compile2 python -B driver.py >compile2.log 2>&1 </dev/null &
# Wait for the three selector totals and ready.
nohup ./launch run ./bench/probe >run.log 2>&1 </dev/null &
# Wait for complete, then inspect timing and parity.
${QWEN4_VENV:-$HOME/qwen4/.venv}/bin/python -B report.py run.log
# Require the audited choices [2, 0, 1, 1] before building the private candidate.
nohup ./launch backend python -B link.py >backend.log 2>&1 </dev/null &
```

The [launcher](launch) runs each job at nice 18 via the existing one-second [monitor](../../jetson/tune/monitor.py). The [device probe](run.csv) sampled a peak of 45.312 °C and 13,014 MiB minimum available memory. The Jetson retains raw commands, generated sources, executables and logs under $HOME/qwen4/dot-experiment/round7. The local two-test suite runs with `python3 -B -m unittest discover -s dot-experiment/round7` and checks packing, signed masks and scoring, including incomplete and invalid results.

The [private backend build](backend.csv) ran from 16:17:40 to 16:19:19 UTC+11. The peak sampled temperature was 46.093 °C, with at least 12,451 MiB available. [Build hashes](qualification.txt) cover the exact probe header reused by the backend, the generated source and the isolated library. Use only a process-local library path ending in dot-experiment/round7/t7 for the experiment. Preserve the separate T6 directory for rollback.
