# Round 129 · Four-row IQ2_XXS gate/up with thinking controls

Hypothesis — The [numerically qualified kernel](../../dot-experiment/group84/README.md) may reduce the 5.187 ms in 15 grouped15 launches on ISTA by about 7%, roughly 0.36 ms per pass. This is a small gain relative to run variability. Keep the [earlier failed GA1A qualifications](../speed94/README.md) unchanged. No promotion to the owner service.

**Control** — Pin [R124](../ista124/README.md), changing only the IQ2_XXS grouped gate path and grid. Verify the R84 probe and packed header before compiling in a fresh private directory. Retain identical expert guards, all other previous paths, 2K, r6, Q8 depth four, cold greedy sampling and batch 128. Run AB, BA, AB with the usual two long requests, one exact edit and then two [specialist 512](../../quality/ista126/README.md) repairs per block in each process. Discard text and save only hashes and counters. Use unchanged R126 delivery and thinking settings without per-token instrumentation.

**Decision** — Require the existing [paired speed gates](../../ista/README.md#qualification) including pooled long generation and wall gains, two pair wins, edit wall time within 5%, exact parity with R96 on all nine outputs and draft counts, matching R124 library controls, four-row marker on B alone, clean guard and recovery. Require all six matched specialist hashes, counts, stop reasons, signals and proposal totals on both arms and at most 2% slower pooled thinking generation or wall rate. Report thinking results separately. No inference about new tasks.

**Rollback** — Follow the [device procedure](../../AGENTS.md#run-jetson-experiments-safely). Check the awake boost72 owner and attached gateway before and after hashing. One guarded job at a time on loopback, abort at 75 °C or under 1,200 MiB available. Restore the original service, lock, ports, SSH and gateway after the trial. Discard a failed candidate.

## 18 December 2026 · Keep four rows in the isolated build

[Matched results](../../results/2026-12-18/lab-129/ista129/pairs/summary.json) · [Build receipt](../../results/2026-12-18/lab-129/ista129/pairs/qualification.txt)

| Workload | R124 generation | Four rows | R124 with requests | Four rows with requests |
| --- | ---: | ---: | ---: | ---: |
| Six long | 45.06 | 45.32 | 42.92 | 43.17 |
| Six specialist 512 | 40.01 | 40.29 | 34.22 | 34.48 |
| Three edits | 56.60 | 57.17 | 36.39 | 36.87 |

Long generation won 45.57 → 45.78, 44.66 → 44.98 and 44.86 → 45.11 tokens/s. The pooled gain was 0.57%, 0.58% with requests. Generation cost fell 83.55 → 83.07 ms per pass. Median first text fell 1.004 → 0.991 s. All six long answers, three exact edits and six thinking repairs preserved their original hashes, routes, counts and stops. Long acceptance remained 4,169 / 6,040 and thinking 2,621 / 4,344. Startup 24–27 seconds, 1,416 MiB minimum available, 47.781 °C peak. Confirmed four-row markers only on B. The owner, SSH, lock, ports and gateway recovered. This confirms a small gain on the used tasks. Other model and caller qualifications remain separate.

Follow [Round 116](../ista116/README.md) with `jetson.ista129`, fresh destinations and the qualified group84 probe on device. Also collect each arm's .rows marker and .thinking hash receipt. Score with `python3 -B -m jetson.ista129.report results/2026-12-18/lab-129/ista129/pairs`.
