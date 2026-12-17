# Round 118 · Share activations across rows

Hypothesis — The [single-row trial](../ista117/README.md) loaded the five activation vectors again for each row. Sharing them between two or four neighbouring rows in registers may help. Keep both original subtotals and per-row parity. Use the same three controls and eight settings, the same guarded launcher and the same predeclared acceptance thresholds as Round 117, changing to seeds 118017 and 118041. Restore the original awake owner and attached gateway. Discard a failed candidate. A passing one earns an isolated paired trial only.

## 17 December 2026 · Qualifies

[Two-seed replay](../../results/2026-12-17/lab-118/probe/summary.json) matched 21,626,880 outputs, guards and inputs. Mode 1 uses four warps, minimum residency four, two rows per warp and no shared staging. Weighted time fell 10.061 → 7.937 and 10.052 → 7.935 ms, down 21.11% and 21.05%. Peak 46.375 °C, minimum 12,636 MiB. The owner recovered. Compare with the independent tensor-core candidate and take the faster qualifying option to a model trial. Use the [Round 117 commands](../ista117/README.md) with the Round 118 directory.
