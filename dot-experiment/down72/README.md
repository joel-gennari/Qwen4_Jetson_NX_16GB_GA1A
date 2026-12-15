# Round 72 · More work per GPU thread group

[Round 71](../down71/README.md) showed that sharing a single activation load across two row pairs helped. The [next test](PLAN.md) extended this to four and eight pairs, with the original winner and the deployed operation both in the comparison. We used two new seeds. **25,559,040 bitwise comparisons passed** including skipped and padded assignments.

| Format | Selected mode | Warps per block | Row pairs per warp |
| --- | ---: | ---: | ---: |
| IQ2_XS | 4 | 4 | 8 |
| IQ2_XXS | 5 | 8 | 8 |
| IQ2_S | 4 | 4 | 8 |

All three formats improved in both the mixed and all-distinct layouts. The weighted mixed time fell by **31.83% and 31.70%** versus the original 32K boost implementation. This reduction applies to one step in model generation. It cannot be used as the change in model throughput.

[Device measurements](../../results/2026-12-16/lab-72/probe/probe.txt) · [Build](../../results/2026-12-16/lab-72/probe/build.csv) · [Probe telemetry](../../results/2026-12-16/lab-72/probe/probe.csv) · [Paired model protocol](../../jetson/speed71/PLAN.md)

Recompute with `python3 -B dot-experiment/down72/score.py results/2026-12-16/lab-72/probe/probe.txt`. The [linker](link.py) verifies the probe, selects the modes again and inserts three narrow dispatch branches in a private copy of the original library. It retains the old paths for other matrix layouts. A one-time log marker per format and host thread lets the comparison check which branches ran.
