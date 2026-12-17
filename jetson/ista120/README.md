# Round 120 · Integrate IQ4_XS for five positions

Hypothesis — The faster qualifying design from the two-row and tensor core screens should reduce the ten milliseconds spent on 36 IQ4_XS calls in the older profile. Select by first seed weighted time among the modes that met both seed requirements. Use the [Round 116 control and acceptance criteria](../ista116/README.md), alternating with an otherwise identical private build. Require actual dispatch on all three IQ4_XS shapes in B and the prior Q8_0 and gate changes on both sides. The tested dispatcher must use native fallback for mismatched shape, sample and channel counts, IDs, fusion, architecture, alignment or strides. Preserve owner settings, one-second guard, rollback and verification.

## 17 December 2026 · Keep the two-row kernel in the lab

[Matched results](../../results/2026-12-17/lab-120/ista120/pairs/summary.json) · [Build hashes](../../results/2026-12-17/lab-120/ista120/pairs/qualification.txt)

Only [Round 118](../../dot-experiment/ista118/README.md) qualified. Dispatch changed only for 2,048 → 12,288, 2,048 → 8,192 and 4,096 → 2,048. Pair rates were 43.40 → 44.60, 42.74 → 43.85 and 42.76 → 43.91 generation tokens/s. Pooled generation rose 42.99 → 44.15 (+2.68%), request throughput 41.05 → 42.13 (+2.63%). Generation took 85.28 ms per pass. The six requests took 138.49 → 134.95 seconds including overhead, median first text 0.991 → 0.977 s. Same 5,685 tokens, cold requests, hashes, route, 4,169 of 6,040 accepted drafts, no cutoffs and three passing edits (15.49 → 15.32 s). Startup took 24–26 seconds. Peak 48.906 °C, minimum 1,491 MiB. SSH, original boost72 profile and mappings, lock, ports and gateway verified after recovery.

Use the [Round 116 procedure](../ista116/README.md) with module `jetson.ista120` and the Round 120 path. Preserve the accepted library and rerun only in a fresh isolated directory.
