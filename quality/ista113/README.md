# Round 113 · Isolated repair alternatives

## Protocol before replay

Hypothesis — With useful host checks, try a cheap answer first and spend 512 thinking tokens only after failure. This could match specialist 512 on ISTA in less time. In-memory copy-on-write should isolate the attempts at negligible cost. Measure storage and model selection separately.

Replay the 14 **used** projects from rounds 111 and 112 on both models. A is direct Off, B is the alternate guidance at Off (guided in 111, focused in 112), C is guided 512. Compare single A and C, A then C on example failure, A then C with two additional caller probes, and A then B then C with the same probes. Also charge all three for eager branching. No grade-based choice. Stop at the first passing branch in priority order or abstain. The example is always required. A failure on the final helper or caller bank ends the task. No feedback or more attempts.

Keep a candidate for fresh testing only if it retains every ISTA C solve, improves verified fixes/hour over C, and makes no incorrect selection. Count original serial request times plus screening and final grading, including failed requests. No concurrency credit. Exclude operator review and load time. Measure three warm CPU branches versus full private byte copies on the same tiny and padded projects over alternating paired trials. Require identical content, isolated replacements, unchanged parent and complete discard. Rollback by dropping all in-memory branches. No deployment, user project access or production changes.

## 17 December 2026 · Development results

[Screen receipts and CPU times](../../results/2026-12-17/lab-113/screens.json) · [Selections, failures and costs](../../results/2026-12-17/lab-113/summary.json)

| Policy | GA1A /14 | Seconds | ISTA /14 | Seconds | ISTA requests |
| --- | ---: | ---: | ---: | ---: | ---: |
| Direct | 9 | 70.6 | 11 | 75.2 | 14 |
| Specialist 512 | 9 | 225.5 | 14 | 269.8 | 14 |
| Example only, A → C | 10 | 109.6 | 13 | 106.5 | 16 |
| Stronger checks, A → C | 11 | 156.1 | 14 | 130.6 | 17 |
| Stronger checks, A → B → C | 12 | 146.4 | 14 | 121.6 | 18 |
| Always run all three | 12 | 361.7 | 14 | 422.8 | 42 |

ISTA needed B on three projects. B solved dispatch waiting and cache misses, and only offer fills needed C. The additional checks caught that last error even though the supplied example passed. On GA1A the same policy abstained on stock batches and highlight selection. The final tests rejected no selections under the stronger rule on either model. Direct alone still had the highest throughput on ISTA, at a cost of three missed repairs. Recheck both conditional policies on fresh tasks before considering use.

Two additional [handwritten checks](probes.py) per project exercise the caller. They are disjoint from the example and all final tests even after converting to helper arguments. The checked example and extra probes share one sandbox invocation. The example-only policy ignores the two extra outcomes but is charged for that invocation. Only the selected answer incurs final grading time. Earlier retry reports charged full grading on discarded answers too. Screening includes amortised parsing and workspace setup. This replay uses existing cold request timings. No production agent ran a live retry loop.

[CPU snapshots](workspace.py) hold immutable helper, caller and optional unchanged bytes in memory. Replacing a whole helper shares the other bytes, and discarding a branch drops its references. There is no arbitrary path, disk checkout, process isolation or writeback API. The existing restricted Mac grader is still required. Over ten alternating warm pairs, the median time to create, inspect and discard three tiny branches was 1.66 µs shared vs 4.61 µs with full copies. With an extra 1 MiB of unchanged bytes, it was 1.68 vs 48.38 µs. Sharing avoids duplicating 3 MiB of payload in that example. These are logical bytes and Mac timings. Neither measures Jetson RAM, filesystem clones or GPU speed. Almost all of the time saved came from skipping inference requests.

Run `python3 -B -m unittest discover -s quality/ista113` and `python3 -B -m quality.ista113.replay` to reproduce the policy comparison from receipts. To collect new screen receipts in a fresh evidence directory, first inspect every eligible function as in [Round 110](../ista110/README.md#reproduce). Use `--reviewed-private PATH` with owner-only review111 and review112 directories below PATH. Never run timing answers or private project code. Keep all proposal text outside Git.
