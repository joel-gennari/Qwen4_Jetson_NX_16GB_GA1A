# When to request another answer

**A Short review after a visible problem was more useful here than switching every answer to Direct.** It still missed bugs that passed both examples. The rule was chosen after seeing the scores. This is a [replay](PLAN.md) of previously measured requests, without new inference. Use the [last-answer button](../../chat/README.md#check-answer) for a supervised second opinion. Leave all automatic checks off if an extra call is unwelcome.

## What we counted

The first attempt uses ordinary drafting. A visible failure means either of the two supplied examples failed, the response violated the required format, or generation hit the token limit. The selector sees no hidden or caller grades. It requests at most one more answer. A Direct retry uses the same original prompt with drafting off. A Short review instead gets the original prompt and first answer in a fresh request with ordinary drafting and 512 reasoning tokens. Neither sees additional test results. The replay scores the second answer whenever selected and charges the request and grading cost of both attempts.

| Previously tested set | Policy | Requests | Verified | Request + grading | Fixes/hour |
| --- | --- | ---: | ---: | ---: | ---: |
| 30, Thinking off | Ordinary only | 30 | 17 | 67.20 s | 911 |
| | Always Direct | 30 | 19 | 100.52 s | 680 |
| | Retry in Direct after a visible failure | 38 | 18 | 94.52 s | 686 |
| | Always review with Short | 60 | 21 | 481.21 s | 157 |
| | Review with Short after a visible failure | 38 | 20 | 198.36 s | 363 |
| Later 12, Thinking off | Ordinary only | 12 | 5 | 29.27 s | 615 |
| | Always review with Short | 24 | 9 | 226.67 s | 143 |
| | Review with Short after a visible failure | 18 | 9 | 138.67 s | 234 |

On the later 12, six targeted reviews retained all four gains in 88 fewer seconds of recorded work. On the 30, eight reviews fixed three and avoided the regression on **diverge** but missed the fixes to **balance** and **recall**. A conditional Direct retry recovered **plateau** but missed **unique_frames**. On six of the 30 with a Short first answer, all displayed checks passed. No retries were selected, including on one hidden failure. Ordinary Short solved five of those six, always Direct solved three.

These totals omit time spent by the user checking outputs, setup, transport between experiments and any change in cache state. Automated grading includes all 82 scoring checks. Browser chat relies on your judgment and never runs them. A human can select different replies. The later 12 have no Direct results. The six Short repeats are not independent projects. Do not add the rows together.

## Replay

Run `python3 -B -m quality.fallback28.report` from the checkout root. Compare with the [saved choices](../../results/2026-12-13/lab-28-fallback/summary.json). The source measurements and limitations are in [Round 25](../direct25/README.md) and [Round 27](../review27/README.md). Test this policy prospectively with new tasks before estimating expected savings.
