# Round 107 · Three additional ISTA gate/up layers

**Hypothesis** — Sharing the IQ2_S expert loads and staging the magnitude table can reduce the 2.40 ms previously spent in three gate/up pairs per verification pass. Only the five-position path for layers 19, 28 and 35 changes. The [standalone screen](../../dot-experiment/ista105/README.md) qualified mode 7 for this comparison. This trial runs while the separate Round 106 Q8_0 probe is being prepared offline.

**Control** — Alternate the [Round 103 winner](../ista103/README.md) with its private copy plus the IQ2_S branch in AB, BA, AB order on the same 2K cold workload. Use unchanged MAXN, 128 batch, Q8 depth four, r6, Off, greedy seed 1. Check the six long requests and three exact edits, draft and route parity, output hashes, dispatch and cutoffs. Require at least two pair wins, both pooled rates higher and at most 5% longer edit time with no guard or parity failures.

**Recovery** — Check the owner before hashing and under lock before cutover. Use the [device procedure](../../AGENTS.md#run-jetson-experiments-safely), preserve all active sessions, run isolated on 18094 and restore the original boost72 model, release the lock and restore the attached gateway. Keep 103 if any check fails.

Use `python3 -B -m unittest discover -s jetson/ista107` then `python3 -B -m jetson.ista107.bundle "$scratch/NAME"` and the [paired procedure](../ista101/README.md). Rescore the synthetic receipts with `python3 -B -m jetson.ista107.report "$results/NAME/pairs"`.

## 17 December 2026 · Retain in the isolated lab

[Measured results](../../results/2026-12-17/lab-107/ista107/pairs/summary.json) · [Build hashes](../../results/2026-12-17/lab-107/ista107/pairs/qualification.txt)

Every pair favoured the additional three IQ2_S gate/up layers. Generation rates were 39.99 → 40.61, 39.41 → 39.95 and 39.49 → 39.95 tokens/s. Dispatch markers confirmed all three new format branches in B. The eligible five-position coverage is 37/40 gate/up pairs and 38/40 down matrices. Three IQ1_S pairs and two IQ3_XXS down projections still fall back.

| Metric | Round 103 | Round 107 |
| --- | ---: | ---: |
| Long generation tokens/s | 39.65 | 40.20 |
| Including request overhead | 37.98 | 38.49 |
| Six long requests, seconds | 149.70 | 147.70 |
| Generation ms/pass | 94.95 | 93.66 |
| Median first text, seconds | 0.994 | 0.998 |
| Edit seconds | 15.71 | 15.70 |
| Minimum available MiB | 1,597 | 1,602 |

Both sides emitted the same 5,685 long tokens and accepted 4,169 of 6,040 proposals. All original hashes and three edit ASTs matched with no cutoffs. Startup ranged from 24 to 27 seconds per load, excluded from request timing. Peak temperature was 49.062 °C. Model, gateway, profile and lock checks passed after recovery. Keep this change for the 2K lab only.
