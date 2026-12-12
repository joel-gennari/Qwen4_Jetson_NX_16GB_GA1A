# Reusing IQ2_XXS weights within five-position verification

[The aggregate diagnostic](../../results/2026-12-12/lab-13/reuse/counts.jsonl) found 23.92 and 23.98 distinct experts out of 40 assignments per layer on the original and newer long tasks. The [combined trace](../../results/2026-12-12/lab-13/dispatch/operators.tsv) put 18.28% of summed kernel time in the clustered IQ2_XXS fused projection. Can a warp decode gate and up weights once for two different positions while keeping separate activations and outputs?

## Comparison

Compare [fused13 mode 6](../fused13/README.md) with [four paired kernels](group.cuh) on synthetic 2,048 → 512 gate and up projections. Keep each warp's two output rows, activation scaling, integer dot products, float accumulation order, warp reductions and SwiGLU. [The builder](build.py) derives the two-activation dot product from the pinned fused13 source. Each candidate first launches one 64-thread group planner on the device. It pairs the first and second occurrence of an expert, then the third and fourth. The remaining occurrence uses the single-position dot routine. Each leader writes both output locations. Its partner block returns before the barrier. The plan uses 40 int2 entries of scratch, allocated once for the standalone fixture. The CUDA event interval includes rebuilding it on **every invocation**, including fully distinct inputs.

| Mode | Warps per block | Requested minimum resident blocks | Pair dot loop unroll |
| --- | ---: | ---: | ---: |
| 1 | 4 | 7 | 1 |
| 2 | 4 | 1 | 2 |
| 3 | 4 | 8 | 2 |
| 4 | 8 | 3 | 1 |

[The fixture](probe.inc) runs two passes with new weights, activations, scales and shuffled route layouts. Check all 20,480 output values per candidate and layout for finite bitwise equality. Test padded, skipped and repeated routes, ten dense repeat patterns and the distinct control for **1,966,080 comparisons** total. For every dense pattern rotate all five modes through each timing slot, reversing order on the second pass. Use five warm-up rotations and twenty measured rotations with eight launches per CUDA event sample. Report nanoseconds per operator call.

| Distinct experts | Count used for weighting | Balanced pairs | Concentrated pairs |
| ---: | ---: | ---: | ---: |
| 16 | 6,723 | 16 | 12 |
| 20 | 14,276 | 20 | 10 |
| 24 | 18,727 | 16 | 8 |
| 28 | 14,964 | 12 | 6 |
| 32 | 9,190 | 8 | 4 |

Round each observed distinct count to the nearest multiple of four, ties upward, clipped to 16–32. These are pooled **all-layer** weights. The diagnostic did not measure how many occurrences each expert had, or identify which layers used IQ2_XXS for gate and up. Split each bucket's weight equally between two synthetic repeat patterns. In the balanced layout experts recur cyclically. In the concentrated layout a few experts recur on all five positions and every other assignment is unique. Each token still has eight different experts. The separate 40-distinct timing is a regression control.

**Stop** unless the same candidate cuts the weighted sum of median durations by at least 5% on each pass, cuts both 24-distinct medians by at least 5% each time, and shows zero slowdown on the 40-distinct control on either pass. These tests cannot establish model speed. A passing method would still need private backend scratch allocation, graph replay checks and matched generation with parity and quality gates.

## Run

Run `python3 -B -m unittest discover -s dot-experiment/group14` locally. Follow [preflight and restoration](../../AGENTS.md#run-jetson-experiments-safely). Copy build.py, group.cuh, probe.inc and score.py to a fresh runtime directory under `dot-experiment/group14`. Require the qualified fused13/t13 header and original round7/bench probe and compiler command. From the runtime root with idle boost, launch the [guarded wrapper](../../jetson/round12/probes) using fresh output paths.

```sh
umask 077
nohup bash round12/probes fresh-group14 group14 >fresh-group14.log 2>&1 </dev/null &
```

Ending the standalone process discards the device allocations. No model loading or backend replacement. Verify stage exit files, guard traces, SSH, profile and restored chat health. Collect probe.txt, exit codes and telemetry only. Run `python3 -B dot-experiment/group14/score.py PATH_TO_PROBE_TXT` to check the gates.

## Decision · 12 December 2026

[Both passes](../../results/2026-12-12/lab-14/group14/probe.txt) matched all values. Mode 3 reduced the weighted median estimate by 20.30% and 20.28% but cost 1.59% and 1.64% with 40 distinct experts. All four variants slowed the fully distinct control. Reject all four. Investigate lower grouping overhead without changing the distinct-route requirement.
