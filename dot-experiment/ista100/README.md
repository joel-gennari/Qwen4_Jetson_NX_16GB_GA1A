# Round 100 · ISTA fused IQ2_XS gate and up projections

[Speed project](../../ista/README.md) · [Profile](../../jetson/ista97/README.md) · [Layer map](../../ista/layers.csv)

**Hypothesis** — Nine pairs of IQ2_XS matrices took 7.56 ms per recorded ISTA pass. Sharing decoded weights across two assignments to the same expert may reduce that time. The [probe](gate.cuh) combines a 512-entry selector table and 128 sign masks, aligned weight reads, and the existing [pair planner and SwiGLU reduction](../group15/README.md). Vary the row tile, activation staging, selector staging, occupancy target and loop unrolling. Use the [Round 71 decoder](../down71/tile.cuh) without altering its integer scaling.

**Control** — Launch the pinned upstream `mul_mat_vec_q_moe<GGML_TYPE_IQ2_XS,2,true>` with grid 256 × 8 and block 32 × 5. Use independently generated up and gate weights, a shared 2,048-element Q8_1 input per token, eight assignments for each of five tokens, 512 outputs per assignment and SwiGLU. Preserve the reference's two accumulation steps per lane and full-warp reduction. Each candidate runs `plan14` within the captured graph on every replay. Its grid Y index is one of the 40 original slots. Paired slots are written once. Negative IDs produce zeros.

**Screen** — Use seeds 100017 and 100041 with the [Round 98 graph replay](../ista98/README.md). Require finite, bit-identical post-SwiGLU output at every row of all 11 variants across skipped, repeated, mixed and all-distinct assignments, including padded ID and activation strides. That is 1,802,240 comparisons. Measure mixed (24 IDs) and distinct (40 IDs) after warmup using 24 samples each of eight launches. Rotate the order and reverse it on the second seed. Choose the fastest eligible mixed median on the first seed. Require at least 10% less mixed time and no distinct slowdown on **both** seeds for that mode. Any error or failed confirmation leaves the original path selected.

**Rollback** — This standalone probe loads no model and installs no library. Follow the [idle device procedure](../../AGENTS.md#run-jetson-experiments-safely). The inherited launcher verifies runtime files, service identity, r88 and idle clients, saves the profile, holds the lock and monitors build and replay separately. Exit at 75 °C or below 1,200 MiB available. Verify the original 32K model, profile, free lock, router and attached gateway after restoration. Keep the source checkout and the isolated Jetson bundle separate.

## Offline checks

From the repository root run `python3 -B -m unittest discover -s dot-experiment/ista100`. The tests check manifest integrity, the launch schedule, output and weight coverage, aligned addressing, C++ template syntax using host declarations, rejection of malformed evidence and held-out confirmation. For private source verification, place the pinned upstream `mmvq.cu` and `vecdotq.cuh` under `$private/cuda/`. Put `ggml-common.h`, the Round 7 bench `command` and `probe.cu`, and the Round 15 `packed.cuh` at the top of that private directory. Run `python3 -B dot-experiment/ista100/check.py "$private"`.

The 17 December offline check matched the pinned sources, all 65,536 sign and magnitude selectors and all 11 generated launch variants. The generated probe SHA-256 was `5e4bac714ec191e14d0b84c2d3c8e3fd2848e18cc8decc00648646ade3bd3193`. The inputs manifest SHA-256 was `782cff65538a9337ff0c286b0b28a66d202a9e5bbaca403c647d645ead1f53d7`. The [device result](#17-december-2026--select-mode-5-for-an-isolated-link) follows below.

## Isolated replay

Generate with `python3 -B dot-experiment/ista100/bundle.py "$scratch/run100"`. Review the bundle and its checksums, then copy it to a fresh private directory directly under the Jetson runtime. After preflight run `nohup bash run100/run first >run100/first.log 2>&1 </dev/null &` from the runtime root. Use a new bundle directory for each attempt because the build creates its own bench. Keep logs and compiled output private. Inspect compiler spill diagnostics, empty probe stderr, telemetry, final exit and restored service before collecting the synthetic probe.txt, build.csv, probe.csv and exit. Run `python3 -B dot-experiment/ista100/report.py "$results"` on those four files.

A qualifying mode permits a separate integration study. Preserve fallback for different formats, shapes, activations, non-contiguous or incompatible strides, bias, scaling and shared experts. Verify the exact production launch guard independently before testing an isolated model build. Do not infer tokens per second from this replay.

## 17 December 2026 · Select mode 5 for an isolated link

The [device replay](../../results/2026-12-17/lab-100/probe/probe.txt) passed 1,802,240 finite bitwise comparisons. [Mode 5](../../results/2026-12-17/lab-100/probe/summary.json) uses four warps, a six-block launch bound, two unrolled steps and four row pairs per warp, with staged selectors and direct activation reads. The compiler reported zero spill loads and stores. Probe stderr was empty.

| Seed | Mixed native → mode 5, µs | Distinct native → mode 5, µs |
| --- | ---: | ---: |
| 100017 | 836.01 → 360.54 | 842.87 → 466.00 |
| 100041 | 843.01 → 359.87 | 842.58 → 465.99 |

Mixed time fell 56.87% and 57.31%. The distinct case improved 44.71% and 44.70%. The guard recorded 49.843 °C peak and 12,628 MiB minimum across compilation and replay. The original 32K service, router, manifests and gateway passed recovery checks.

For integration the private device header has SHA-256 `742ae30a476e60e11729dc26a16e5359dcd4cc6aef5c4c84883af0a8444986d8`. The header includes the existing decode71 definition for the standalone fixture. In a down72 sibling include that definition only once. Reuse the matching version already in tile.cuh. Keep the remaining [gate kernel](gate.cuh) byte-identical and pin the [Round 99 library inputs](../../results/2026-12-17/lab-99/ista99/pairs/qualification.txt). The first full-model comparison must isolate this branch.
