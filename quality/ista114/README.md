# Round 114 · Fresh branch validation

## Decision before generation

The [development replay](../ista113/README.md) suggests two extra host checks can catch wrong answers quickly. On six unseen Python projects, test whether direct Off → focused Off → specialist 512, stopping after the first successful screen, keeps all the ISTA specialist solves at lower total time. Require zero selected answers failing final checks. Compare skipping the middle branch under the same criteria. Prefer three only if it solves more or ties with lower time. Compare both models under the same rule, requiring more solves and more verified fixes/hour for a combined win. No default change from this small study.

Use the [frozen bank and probe hashes](../ista110/branch.json), [reviewed fixtures](test_repairs.py) and [Round 110 procedure](../ista110/README.md#reproduce) with stage `branch`, GA1A first. Same 2K context, MAXN, r6 coding, depth four, batch 128, greedy seed 1, presence penalty 1.5 and 1,024 total tokens. Generate all three proposals separately with cold prompt cache, rotating order, to measure every comparison on identical outputs. Only one inference job at a time. Keep the example in the prompt. Neither the two host probes nor the final tests go to either model. Inspect proposals before restricted grading. Replay [the fixed rules](../ista113/replay.py) without feedback. Account for requests, checks and abstentions separately. Times are serial estimates excluding setup, transfer and human review.

Stop for guard failures at 75 °C or below 1,200 MiB available. Restore the awake owner boost72 model and r88, release the lock, restore the attached gateway and verify access. Drop scratch branches after checking. No changes to operating settings.

## 17 December 2026 · Reject early stopping as a default

[First passes](../../results/2026-12-17/lab-114/repairs/summary.json) · [Caller screens](../../results/2026-12-17/lab-114/screens.json) · [Policy replay](../../results/2026-12-17/lab-114/summary.json)

| Condition | GA1A /6 | Seconds | ISTA /6 | Seconds |
| --- | ---: | ---: | ---: | ---: |
| Direct Off | 2 | 30.1 | 1 | 39.2 |
| Focused Off | 3 | 32.2 | 1 | 59.4 |
| Specialist 512 | 2 | 119.9 | 5 | 119.8 |
| Example alone → specialist | 3 | 95.1 | 3 | 80.5 |
| Extra checks → specialist | 3 | 95.1 | 4 | 120.0 |
| Extra checks → focused → specialist | 4 | 93.2 | 4 | 144.9 |
| Always generate three | 4 | 181.9 | 4 | 218.1 |

Both stronger policies missed a ranking defect. A tie could cross the limit on the number of rows while still meeting the rank limit. The final checks caught it. ISTA specialist 512 fixed it on its own, but early stopping selected the wrong direct answer. All three ISTA branches treated original job order as time order in scheduling. The screen correctly abstained there. On ISTA, two attempts reached 120 verified fixes/hour, three reached 99 and specialist 512 reached 150. The three-attempt policy tied GA1A on solves and lost on speed. Keep specialist 512 in the lab. Investigate adding checked examples directly to the prompt. All six tasks are now used.

The 36 live requests finished without cutoffs or thinking signal errors. Strict delivery rejected one ISTA direct response and two focused responses. The grader disallowed one GA1A direct use of nonlocal. The guard minimum was 1,540 MiB and peak 49.218 °C across model loads. SSH, boost72, r88, lock, ports and gateway checks passed after recovery.

Use `python3 -B -m quality.ista113.replay --fresh` to rescore the receipts. For new screens supply `--reviewed-private PATH` only after the supervised inspection, with review114 under PATH. Use fresh destinations. No model responses are in the evidence.
