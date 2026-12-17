# Round 112 · Harder Python repairs

## Rules before generation

**Hypothesis** — ISTA sometimes adds an explanation before the code block. Explicitly stating how to begin and end the reply, with the contract taking precedence over the faulty implementation, may improve delivery. Test the [focused prompt](../../ista/repair.py) with 256 thinking tokens as a potential lower-cost alternative to the 512 specialist control. Harder contracts also test whether a passing public example misses hidden regressions.

Use six unseen projects. On each model compare direct Off, focused Off, focused 256, focused 512 and the existing GA1A specialist 512. Hold the prompt fixed in the focused budget sweep. Compare prompt wording at Off and 512 separately. The primary cross-model comparison uses focused 256 on both. Require more first-pass solves and higher verified fixes per hour for a combined win. Prefer focused 256 within ISTA only if it at least matches specialist 512 and direct solves, has no additional delivery failures and improves verified rate over specialist 512. A tie in solves between models leaves speed as a separate observation.

Use the same [guarded launcher, settings and strict grading](../ista110/README.md) with GA1A first. No tool use, feedback or live retries. Replay the direct-to-specialist-512 policy on both with the separate public check. Report failed repairs the example did not catch. Restore the attached owner gateway after the original model and experiment lock, and verify the normal 32K service. Leave production unchanged.

Run the Round 110 tests and this suite before building. Use the same commands with stage `challenge` in place of dev. For the retry replay use both `--challenge` and `--matched-direct`. Use new device, evidence and private review directories.
