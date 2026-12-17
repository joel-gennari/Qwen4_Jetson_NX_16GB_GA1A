# Round 114 · Fresh branch validation

## Decision before generation

The [development replay](../ista113/README.md) suggests two extra host checks can catch wrong answers quickly. On six unseen Python projects, test whether direct Off → focused Off → specialist 512, stopping after the first successful screen, keeps all the ISTA specialist solves at lower total time. Require zero selected answers failing final checks. Compare skipping the middle branch under the same criteria. Prefer three only if it solves more or ties with lower time. Compare both models under the same rule, requiring more solves and more verified fixes/hour for a combined win. No default change from this small study.

Use the [frozen bank and probe hashes](../ista110/branch.json), [reviewed fixtures](test_repairs.py) and [Round 110 procedure](../ista110/README.md#reproduce) with stage `branch`, GA1A first. Same 2K context, MAXN, r6 coding, depth four, batch 128, greedy seed 1, presence penalty 1.5 and 1,024 total tokens. Generate all three proposals separately with cold prompt cache, rotating order, to measure every comparison on identical outputs. Only one inference job at a time. Keep the example in the prompt. Neither the two host probes nor the final tests go to either model. Inspect proposals before restricted grading. Replay [the fixed rules](../ista113/replay.py) without feedback. Account for requests, checks and abstentions separately. Times are serial estimates excluding setup, transfer and human review.

Stop for guard failures at 75 °C or below 1,200 MiB available. Restore the awake owner boost72 model and r88, release the lock, restore the attached gateway and verify access. Drop scratch branches after checking. No changes to operating settings.
