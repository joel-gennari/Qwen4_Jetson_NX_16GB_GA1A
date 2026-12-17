# Round 122 · IQ1_S gate and up projections

Hypothesis — Stage the 2,048 IQ1_S grid entries and share decoding on repeated assignments in layers 1, 4 and 5. Use the [Round 100](../ista100/README.md) paired gate schedule with the native IQ1_S control and explicit Q8_1 activation sums. Require exact finite parity on skipped, repeated, mixed and distinct assignments including padded strides. Select on seed 122017, confirm on 122041. Require at least 10% savings on mixed routes with no distinct slowdown on both seeds. Otherwise retain native. Same guard, isolated launch and rollback as Round 100. No installation.

## 17 December 2026 · Advance mode 7

[Standalone replay](../../results/2026-12-17/lab-122/probe/summary.json) matched 1,802,240 outputs. Staging both table and activations, four warps and four row pairs per warp cut mixed time 566 → 265 µs and 568 → 263 µs. Distinct routes fell 570 → 338 µs on both seeds. No reported spills or probe errors. Peak 47.187 °C and minimum available 12,626 MiB. Owner checks passed after recovery. Test the model separately after the down comparison.
