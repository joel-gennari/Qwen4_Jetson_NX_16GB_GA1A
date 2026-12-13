# Can Qwen start with the work every choice needs?

**Keep drafting the likely answer immediately. Test shared work first when it can stand alone.** For example, if all three options need exactly the same input parser and differ only in pricing, Qwen could finish the parser in memory and then draft the likely pricing rule. A change of rule could preserve the parser. If the decision affects which input fields are valid, the parser itself depends on the answer.

## How much work survived a change of rule?

[Round 34](../overlap34/README.md) measured four short Python tasks. Drafts took **3.87–6.76 seconds**. After switching to the opposite rule, Qwen either started fresh or received its completed draft as untrusted reference. Both approaches solved all four. This [offline analysis](PLAN.md) compared the text of those same answers.

| Task | Matching lines after restart | Matching lines with draft supplied | Time saved with draft |
| --- | ---: | ---: | ---: |
| Shipping | 0/3 | 2/3 | −2.18 s |
| Tied scores | 5/9 | 8/9 | +1.03 s |
| Repeated values | 0/1 | 0/1 | −0.09 s |
| Bonus threshold | 0/3 | 1/2 | +2.13 s |
| **Total** | **5/16** | **11/15** | **+0.90 s** |

The [counts](../../results/2026-12-13/lab-36/overlap.json) use the longest sequence of identical body lines in order. They exclude function signatures, comments, blank lines and docstrings. Only **one** fresh correction began with a matching body line. With the draft supplied, three did. The tied-score function accounts for eight of the eleven matching lines.

**No code was directly spliced into the answer.** Each correction regenerated the complete function. Both paths reused only 13 cached input tokens per task. Generated tokens including thinking fell from 697 to 556, yet total wait after changing course fell just **5.0%**, from 17.84 to 16.95 seconds. Passing the draft back costs extra input processing. Text overlap cannot establish how much thinking or processing was reusable. We have no measured salvage rate for a two-minute draft.

## When would doing shared work first pay?

The likely-answer approach can already save up to the shorter of the decision time and draft duration on confirmation. Shared work has to improve the **changed** cases enough to cover any extra time users experience across **all** cases, including slower confirmations.

Suppose 25% of users change direction. If a completed independent component saves 40 seconds on each change, that is **10 seconds per request** on average. An extra two seconds per request would still leave eight seconds saved. This would work for either a two- or three-minute draft if the user decides late enough. If they decide after three seconds, even perfect reuse of those three seconds buys at most 0.75 seconds on average. An unfinished component may save nothing. These examples assume the new method changes no other timings or outcomes. The probabilities and savings are illustrative.

[A later Three.js test](../scene38/README.md) changed a kite to a light after three minutes. It isolated the prop by hand and measured a 20.77 s shorter correction, with format and alignment failures.

## Next test on the single model slot

- Ask the clarification immediately. Use the existing Check task pass to flag a self-contained, independently verifiable component only when all plausible options share its contract. Avoid another planning request. Fall back to the ordinary likely answer when uncertain.
- In an isolated experiment, finish that component first, then continue the likely branch. Keep the component and branch separate in volatile memory, bound to the original request and context. On correction, drop the branch. Retain a complete component only if its inputs, interface and dependencies still match the confirmed rule. Otherwise restart. Never publish, save, run, review or enter a draft in history before confirmation.
- Compare against current drafting on fresh multi-function tasks including cases with no common work. Alternate matched trials with early, late and post-completion decisions. Count all planning, cancellation, reassembly and validation costs, correct fixes per hour, lost solves, stale rule failures and time the slot stays busy. Require real time savings without losing correctness. Keep the current browser behavior until verified.

## Reproduce

```sh
python3 -B -m quality.shared36.report | diff - results/2026-12-13/lab-36/overlap.json
python3 -B -m unittest discover -s quality/shared36
```

The public replay sums stored counts and [measured timings](../../results/2026-12-13/lab-34/run.json). To recompute line matches privately, add `--answers PATH_TO_REVIEWED_ANSWERS` to the report command. The script checks all 24 recorded answer hashes and both draft reference hashes per task. It parses text only and never executes answers.
