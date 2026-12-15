# Round 71 · Sharing activations across output rows

The [eight alternatives](PLAN.md) share activation data across rows of a GPU block. Each alternative must match the result of the deployed operation bit for bit, including skipped assignments and padded inputs. The timer includes building the list of repeated expert assignments. All **15,728,640 comparisons** passed.

| Format | 24 experts, seed 1, µs | 24 experts, seed 2, µs | Decision |
| --- | ---: | ---: | --- |
| IQ2_XS | 301.32 → 260.90 | 304.38 → 264.29 | Mode 7 |
| IQ2_XXS | 331.05 → 268.41 | 329.98 → 267.99 | Keep control |
| IQ2_S | 387.98 → 274.30 | 384.06 → 276.10 | Mode 7 |

With 40 distinct experts, mode 7 increased IQ2_XXS median time on both seeds. Keeping the existing path for this format, the layer-weighted time dropped **14.48% and 14.03%** in the mixed layout. Both selected formats improved at 40 distinct experts as well.

[Device measurements](../../results/2026-12-16/lab-71/probe/probe.txt) · [Build](../../results/2026-12-16/lab-71/probe/build.csv) · [Probe telemetry](../../results/2026-12-16/lab-71/probe/probe.csv)

Run `python3 -B dot-experiment/down71/score.py results/2026-12-16/lab-71/probe/probe.txt` to recompute. GPU timing measures the operation alone. We tested [larger tiles](../down72/PLAN.md) before linking any winner. Round 72 reuses the kernel and build helpers here.
