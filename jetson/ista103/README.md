# Round 103 · IQ3_S gate and up in ISTA

**Hypothesis** — Adding [IQ3_S mode 1](../../dot-experiment/ista102/README.md) to the [Round 101 build](../ista101/README.md) saves time on seven fused gate/up pairs. Reuse the existing IQ3_S decoder, gate planner and SwiGLU reduction. Preserve the first gate kernel and all down branches. The unsupported paths stay unchanged.

**Control and decision** — Run three cold pairs AB, BA, AB with the [previous criteria](../ista99/README.md). A uses the exact Round 101 winner. B adds only the IQ3_S branch. Use the original 2K slot, 128 batch, Q8 draft depth four, r6 routing, Off and greedy seed 1. Require the expected dispatches, all original answer and draft checks, three edits, no more than 5% extra edit time, both pooled rates higher and at least two pair wins.

**Rollback** — On the idle device follow the [checked procedure](../../AGENTS.md#run-jetson-experiments-safely). Use a fresh bundle and a private sibling directory under the runtime. Guard each process and verify recovery of boost72, the r88 router and the attached gateway.

## 17 December 2026 · Keep both gates in the lab

[Paired results](../../results/2026-12-17/lab-103/ista103/pairs/summary.json) · [Private build hashes](../../results/2026-12-17/lab-103/ista103/pairs/qualification.txt)

The added branch won all three pairs, 38.89 → 40.01, 38.16 → 39.45 and 38.36 → 39.59 generation tokens/s. Both arms reproduced the frozen ISTA answers, counts and routes without cutoffs. There were 4,169 accepted proposals out of 6,040 on each side. Three of three exact edits passed on both. First text was 7 ms later on the median. Startup took 24–26 s per arm, outside the request measurements.

| Six coding jobs and three edits | IQ2_XS gate | Both gates |
| --- | ---: | ---: |
| Long generation tokens/s | 38.49 | 39.70 |
| With request overhead | 36.94 | 38.04 |
| Long request seconds | 153.91 | 149.45 |
| Generation ms/pass | 97.80 | 94.83 |
| Median first text seconds | 0.985 | 0.992 |
| Edit seconds | 15.76 | 15.43 |
| Minimum available MiB | 1,506 | 1,495 |

The 34 specialised gate/up pairs include 15 IQ2_XXS, nine IQ2_XS, seven IQ3_S and three IQ1_M. It covers only the five-position verification layout. Keep this experiment at 2K pending a separate capacity evaluation.

Use `python3 -B -m unittest discover -s jetson/ista103` and `python3 -B -m jetson.ista103.report results/2026-12-17/lab-103/ista103/pairs`. To repeat use `python3 -B -m jetson.ista103.bundle "$scratch/NAME"` and the [same isolated procedure](../ista101/README.md). Preserve the relative name of the bundle above the evidence directory.
