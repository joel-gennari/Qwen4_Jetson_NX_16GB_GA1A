# Round 102 · ISTA IQ3_S gate and up projections

**Hypothesis** — The [matched trace](../../jetson/ista97/README.md) recorded 6.43 ms per pass at the seven fused IQ3_S pairs in [layers](../../ista/layers.csv) 16, 20, 32, 33, 36, 38 and 39. Reusing the [IQ3_S decoder](../ista98/iq3.cuh) across paired expert assignments may reduce that time. Apply the [Round 100](../ista100/README.md) tile layout, staging alternatives and full-warp SwiGLU reduction to both projections. Use the 512-entry IQ3_S grid and PRMT sign expansion. Measure the full graph replay, including rebuilding the pairing plan.

**Control** — Use the pinned upstream `mul_mat_vec_q_moe<GGML_TYPE_IQ3_S,2,true>` with independent up and gate weights, SwiGLU, five positions, eight experts per position, 2,048 input values and 512 outputs. Each position shares one Q8_1 activation vector across routes. Keep the two native accumulation steps per lane. The standalone probe loads no model.

**Qualification** — With fresh seeds 102017 and 102041 require all 1,802,240 post-SwiGLU outputs to be finite and bit-identical to native across the 11 candidates. Cover skipped, repeated, mixed and distinct assignments with padded and contiguous strides. Warm up and rotate the order, reversing on seed two. For 24-ID mixed and 40-ID distinct layouts take medians of 24 samples of eight graph launches. Select the fastest eligible mixed mode on seed one. Require at least 10% lower mixed time with no distinct regression on both seeds for that same mode. Keep the existing path after any failure. A successful replay qualifies only for an isolated integration test.

**Rollback** — Use the [device procedure](../../AGENTS.md#run-jetson-experiments-safely) on the idle, awake reference with an attached gateway. The [bundle](bundle.py) retains the Round 100 launcher, lock, owner and client checks, saved profile, separate build and replay monitors, exit trap and gateway smoke checks. Stop at 75 °C or below 1,200 MiB available. Confirm the original 32K service, r88 maps, idle slot, free trial port and lock, profile, manifests and gateway after restoration. Keep all runtime libraries and profiles unchanged.

## Reproduce

From the repository root run `python3 -B -m unittest discover -s dot-experiment/ista102` and `python3 -B dot-experiment/ista102/check.py "$private"` using the [Round 100 source layout](../ista100/README.md#offline-checks). The offline check verified all seven pairs and all 8,192 combinations of grid index and four sign bits against signed byte values. Host C++ checks instantiate all variants. GPU compilation, bitwise output parity and timings require a guarded replay.

Generate with `python3 -B dot-experiment/ista102/bundle.py "$scratch/run102"`. Check the generated inputs.sha256 digest against `0dd3c52fa2f15cdaf1c25d1ca1213946cfd0938c03a4021231eb7563068c9392`. Transfer the bundle to a fresh private directory directly under the reference runtime. After preflight, run `nohup bash run102/run probe >run102/probe-launch.log 2>&1 </dev/null &` from the runtime root. Review private build diagnostics for register spills, require empty probe stderr, and verify recovery. Collect only probe.txt, build.csv, probe.csv and exit in a fresh evidence directory. Run `python3 -B dot-experiment/ista102/report.py "$results"` there by passing the directory from the checkout root.

## Reuse after qualification

The generated standalone tile.cuh includes decode98.cuh followed by gate102.cuh. The latter holds only the new `swiglu102` and `gate102` templates. Its SHA-256 is `2851f06f1f8d5804867105300f6b819de9c19e7d816b05242fdb985a7011279e`. For a private integration use just that gate header after the [Round 99 iq3.cuh](../../results/2026-12-17/lab-99/ista99/pairs/qualification.txt), which already contains the identical decoder. Use the existing packed.cuh for `plan14` and `write14`. Preserve fallback for every unsupported type, fusion, activation, layout and geometry. Compare only this branch against the last accepted isolated model before claiming any throughput gain.

## 17 December 2026 · Qualify mode 1 for isolated comparison

The [two-seed replay](../../results/2026-12-17/lab-102/probe/probe.txt) passed all 1,802,240 finite bitwise checks across 11 variants. No compiler spills or probe errors were recorded. [Mode 1](../../results/2026-12-17/lab-102/probe/summary.json) uses four warps, a six-block launch bound, the shared selector table and direct activation reads. Its loop retains both native accumulation steps.

| Seed | Mixed native → mode 1, µs | Distinct native → mode 1, µs |
| --- | ---: | ---: |
| 102017 | 911.11 → 461.67 | 915.10 → 615.47 |
| 102041 | 913.78 → 462.31 | 914.93 → 667.28 |

The mixed saving was 49.33% and 49.41%. The all-distinct saving varied from 32.74% to 27.07%. The build and replay peaked at 49.25 °C with 12,633 MiB available at minimum. The original 32K owner, r88 and gateway were restored and checked. Include the selected variant only in a separate model trial.
