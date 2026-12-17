# Round 123 · Final two down projections

Hypothesis — Sharing IQ3_XXS decoding in layers 26 and 32 should save part of the time in the two remaining native down calls. Use [Round 120](../ista120/README.md) as the isolated control, changing only the five-position IQ3_XXS down path. Reuse the exact IQ3_S guards, adding a distinct dispatch receipt. Keep the [qualification criteria](../../ista/README.md#qualification), including all three alternating pairs, positive pooled generation and request gains, two pair wins, exact outputs, routes, draft counts and three edits with at most 5% slowdown. Use the same idle preflight, guard and recovery procedure as Round 116. Discard a failed candidate and restore the original owner installation.

## 18 December 2026 · Retain the isolated build

[Paired comparison](../../results/2026-12-18/lab-123/ista123/pairs/summary.json) · [Build receipt](../../results/2026-12-18/lab-123/ista123/pairs/qualification.txt)

All three pairs improved (44.52 → 45.17, 43.68 → 44.47 and 43.81 → 44.51 tokens/s). Pooled generation reached 44.74 vs 44.03 (+1.61%), 42.66 vs 41.97 with overhead. Six long jobs took 133.26 vs 135.44 seconds, median first text 0.972 vs 1.005 s. Warm generation cost 84.14 ms per pass. All hashes, routes, draft counts (4,169 accepted of 6,040) and 5,685 tokens matched with no cutoffs. Three exact edits took 15.33 vs 15.36 seconds. Startup 24–27 s, minimum available 1,543 MiB, peak 48.656 °C. Guard, owner service recovery and gateway checks passed. The five-position down path now covers all 40 layers.

Use the same [paired procedure](../ista116/README.md) with `jetson.ista123` and new output directories. For rescoring, the evidence is under results/2026-12-18.
