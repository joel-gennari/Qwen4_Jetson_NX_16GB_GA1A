# Round 112 · Harder Python repairs

## Rules before generation

**Hypothesis** — ISTA sometimes adds an explanation before the code block. Explicitly stating how to begin and end the reply, with the contract taking precedence over the faulty implementation, may improve delivery. Test the [focused prompt](../../ista/repair.py) with 256 thinking tokens as a potential lower-cost alternative to the 512 specialist control. Harder contracts also test whether a passing public example misses hidden regressions.

Use six unseen projects. On each model compare direct Off, focused Off, focused 256, focused 512 and the existing GA1A specialist 512. Hold the prompt fixed in the focused budget sweep. Compare prompt wording at Off and 512 separately. The primary cross-model comparison uses focused 256 on both. Require more first-pass solves and higher verified fixes per hour for a combined win. Prefer focused 256 within ISTA only if it at least matches specialist 512 and direct solves, has no additional delivery failures and improves verified rate over specialist 512. A tie in solves between models leaves speed as a separate observation.

Use the same [guarded launcher, settings and strict grading](../ista110/README.md) with GA1A first. No tool use, feedback or live retries. Replay the direct-to-specialist-512 policy on both with the separate public check. Report failed repairs the example did not catch. Restore the attached owner gateway after the original model and experiment lock, and verify the normal 32K service. Leave production unchanged.

Run the Round 110 tests and this suite before building. Use the same commands with stage `challenge` in place of dev. For the retry replay use both `--challenge` and `--matched-direct`. Use new device, evidence and private review directories.

## 17 December 2026 · Results

[First attempts](../../results/2026-12-17/lab-112/repairs/summary.json) · [Restricted grades](../../results/2026-12-17/lab-112/repairs/grades.json) · [Visible-example retry replay](../../results/2026-12-17/lab-112/repairs/direct_retry.json)

| Matched condition | GA1A /6 | Request s | Verified/h | ISTA /6 | Request s | Verified/h |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Direct Off | 2 | 38.29 | 186 | 4 | 32.83 | 433 |
| Focused Off | 3 | 29.62 | 360 | 4 | 40.70 | 351 |
| Focused 256 | 3 | 70.47 | 153 | 2 | 85.88 | 83 |
| Focused 512 | 5 | 101.47 | 177 | 4 | 115.41 | 124 |
| GA1A specialist 512 | 3 | 98.74 | 109 | 6 | 117.70 | 183 |

Reject the primary focused 256 candidate. All four of its ISTA failures passed the supplied example. These functions mishandled a transient stock deficit, scoring ties or clip boundaries, self-dependencies, or the order and identity of filled offers. Doubling the budget recovered two solves. At the same 512 budget, switching to the GA1A specialist recovered the remaining two. The best result on this small study was a control condition. Prompt choice mattered in opposite directions at 512, where GA1A solved more with focused wording.

One GA1A focused 256 answer used set.issubset. One ISTA direct answer used set.difference_update. Both were rejected as unsupported by the frozen sandbox before functional testing. Neither affects the specialist 512 result. Even granting both a hypothetical pass would preserve the observed ranking for each affected comparison. The retry replay counted these restrictions as visible failures where applicable. It took ISTA direct from four to five solves and left GA1A direct at two. One ISTA and three GA1A functional misses passed the visible test, so a retry based on that test alone could never address them.

All 60 requests finished without cutoffs or reasoning signal mismatches. The guard minimum was 1,567 MiB and peak temperature 49.593 °C. The owner model, r88 and gateway recovered. Keep the 2K lab separate. All six projects are used.

## Matched results across the two unseen sets

Run `python3 -B -m ista.repairs` to reconstruct the [pooled comparison](../../results/2026-12-17/lab-112/matched.json) including [Round 111](../ista110/README.md#17-december-2026--confirmation-results). Exclude the six development repairs. Only direct Off and specialist 512 ran with identical settings on all 14. The direct retry row replays those same responses offline. It is a separate estimate. Totals include grading and all attempted requests. They exclude human review, model startup and transfer. Rates are extrapolations for short functions.

| Condition | GA1A /14 | Total s | Verified/h | ISTA /14 | Total s | Verified/h |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Direct Off | 9 | 70.61 | 459 | 11 | 75.18 | 527 |
| Specialist 512 | 9 | 225.48 | 144 | 14 | 269.83 | 187 |
| Direct plus one conditional retry | 10 | 109.61 | 328 | 13 | 106.41 | 440 |

ISTA had the highest first-pass accuracy with specialist 512 and its highest verified rate with direct Off. Direct plus one Short retry recovered two failures in the replay. The small sample and the selection of guidance after seeing multiple conditions limit generalisation. Require independent multi-file work before recommending any production change.
