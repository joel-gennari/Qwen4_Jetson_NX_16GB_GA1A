# Round 98 · IQ3_S expert down projection

[ISTA speed project](../../ista/README.md) · [Layer map](../../ista/layers.csv)

**Hypothesis** — On SM87 a 16-lane reduction, byte sign expansion with PRMT, shared activation loads and reuse of repeated expert weights can reduce the cost of ISTA's 16 IQ3_S down projections. Compare against the pinned native `mul_mat_vec_q_moe<IQ3_S,2,false>` at five tokens, eight assignments each, 512 inputs and 2,048 outputs. Hold activation format, seeds, graph replay and input IDs fixed across variants. Include route pairing in the timing. The probe has no inference dispatch and loads no model.

**Screen** — Use the [Round 71 fixture](../down71/build.py) with two new seeds, 98017 and 98041. Check finite, byte-identical results in skipped, repeated, mixed and all-distinct layouts including padding. After warmup, rotate order and reverse it for the second seed. For each seed and timed layout take the median of 24 measurements of eight graph launches each. Select the fastest mixed mode on seed one with at least 10% lower time and no all-distinct regression. Require both conditions again for the same mode on seed two. A pass qualifies only for an isolated link and model comparison.

**Rollback** — Run the [generated launcher](bundle.py) on an idle reference under the [device procedure](../../AGENTS.md#run-jetson-experiments-safely). Use a new sibling directory under the runtime root. Verify service identity, lock and guard both compilation and replay. Restore the unchanged model, lock availability and original attached gateway on exit. Leave every runtime library and profile intact.

## 17 December 2026 · Mode 7 qualified for an isolated model test

[Measurements](../../results/2026-12-17/lab-98/probe/probe.txt) · [Summary](../../results/2026-12-17/lab-98/probe/summary.json) · [Decoder](iq3.cuh)

All **7,208,960** output comparisons passed across 11 variants, two seeds and four layouts. Mode 7 uses four warps, eight row pairs per warp, staged activations and a shared 512-entry codebook. Every kernel rebuilds the expert assignment plan inside the timed graph. Timings are per projection and include that plan.

| Seed | Mixed native → mode 7, µs | All distinct native → mode 7, µs |
| --- | ---: | ---: |
| 98017 | 997.47 → 274.63 | 1,003.18 → 336.00 |
| 98041 | 989.51 → 272.75 | 1,003.00 → 335.90 |

The first [standalone build](../../results/2026-12-17/lab-98/first/exit) failed to link a host assertion in the reference fast-division helper. The successful repeat passed the precomputed tuple for divisor eight. The fixture statically checks eight routes. All candidate and reference GPU arithmetic stayed unchanged. Compilation and replay peaked at 48.156 °C with at least 12,628 MiB available. Both attempts restored the original model and gateway.

Run `python3 -B -m unittest discover -s dot-experiment/ista98` and generate a fresh bundle with `python3 -B dot-experiment/ista98/bundle.py "$scratch/ista98b"`. The device needs the pinned Round 7 probe, compiler arguments and group15 header. Use a new private directory under the runtime root, then under the preflight above launch `nohup bash ista98b/run probe >ista98b/run.log 2>&1 </dev/null &` using that fresh directory name. Keep the raw build log private. Recheck the recorded result locally with `python3 -B dot-experiment/ista98/report.py results/2026-12-17/lab-98/probe`.
