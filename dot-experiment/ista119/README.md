# Round 119 · Tensor core IQ4_XS with the native reduction order

Hypothesis — A signed integer tensor core operation can score 16 weight rows against five active columns together. Preserve per-32-value scaling and both native subtotals before performing the same floating point reduction tree. Compare four, eight and sixteen warps, with optional weight or activation staging.

Use the [Round 117 protocol](../ista117/README.md), original pinned native control, seeds 119017 and 119041. Require the same parity, timing and guard criteria. Qualify the fastest mode on the first seed only if savings reach 10% on both, with no shape more than 2% slower. Use SM87 only, one isolated workload, and restore and verify the owner and gateway on exit. A failed test leaves the accepted library unchanged.

## 17 December 2026 · Reject

[Device results](../../results/2026-12-17/lab-119/probe/summary.json) passed 21,626,880 output comparisons plus guards and immutable inputs. Mode 4 took 9.820 and 9.822 ms weighted against 10.057 and 10.058 ms. Savings of 2.36% and 2.35% missed the threshold. Peak 45.093 °C and minimum available 12,614 MiB. Verified owner recovery. Advance [Round 118](../ista118/README.md) alone. Reproduce with the [Round 117 commands](../ista117/README.md) under the Round 119 directory.
