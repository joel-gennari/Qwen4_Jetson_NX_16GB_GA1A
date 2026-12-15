# Round 70 · Q8 projection

The [earlier two-stage test](../q814/README.md) improved by 7% on this shape, below threshold. On 8,192 × 260 Q8_0 HC projections, test whether deeper prefetch or cooperative contiguous transfers across warps improve on the pinned direct MMQ kernel. Preserve MMA instructions, activation fragments, weight bytes, per-warp unit order and reduction. Use SM87 only.

| Mode | Units per warp per stage | Stages | Pitch in bytes | Partial tile | Loop unroll |
| --- | --- | --- | --- | --- | --- |
| 0 | 2 | 2 | 544 | pinned | pinned |
| 1 | 1 | 3 | 272 | full | 1 |
| 2 | 1 | 4 | 272 | full | 1 |
| 3 | 1 | 3 | 272 | trimmed | 2 |
| 4 | 2 cooperative | 2 | 544 | full | 1 |
| 5 | 2 cooperative | 2 | 560 | full | 1 |
| 6 | 2 cooperative | 2 | 560 | trimmed | 2 |

Use the [existing fixture](../q814/probe.cu) with new seeds 70103 and 70419. Require finite bitwise parity for all 6 modes, 16 tensors, four and five columns, dense and padded output and intact guard words. Time dense CUDA graphs of 16 launches on changing inputs, rotating seven modes over 14 warmups and 28 measured rounds. Reverse direction for seed two. Choose the smallest sum of both median times on seed one among modes reducing both by at least 10%. Require this mode to repeat both gains on seed two without reselection. A negative decision yields no candidate. Only a positive result warrants guarded inference, dispatch and response parity checks.

Run local tests from the root with `python3 -B -m unittest discover -s dot-experiment/hc70`. Use the [guarded wrapper](../../jetson/round12/probes) on idle boost with a fresh output directory, named hc70 under dot-experiment, keeping q814, next/bench and verify12 intact. The standalone probe exits without replacing any runtime library. Check hashes, telemetry, exits, SSH and restored chat.
