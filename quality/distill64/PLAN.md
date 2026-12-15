# Round 64 · Can Qwen4 distil a conversation into a literal request?

Use an isolated client on idle 32K IQ1_M boost. No service, model or chat changes. Stop the client to roll back. Use the [guarded launcher](../decomp45/run), cold requests, seed 1 and greedy sampling. Never execute replies or save reasoning. Keep visible text outside Git. Qualify the transport and output limits on the separate proof example before scoring. A cutoff or a wrong direct answer there needs investigation first.

Freeze separate development and confirmation sets before scoring. Use synthetic conversations with corrections, distractions and earlier requirements, with short exact answers. Give each user turn its own message, separated by a neutral acknowledgement. Attach any fixed material verbatim to the last message. Never send the answer key or grading criteria to inference.

- **Direct** uses the conversation and 1,536 thinking tokens.
- **Distilled** spends up to 1,024 thinking tokens interpreting the conversation. A new request sees only the resulting instruction and any fixed material, with 512 thinking tokens. No solver history, plan, specialist, tools or retries.
- **Both** reuses the exact same interpretation with the conversation kept authoritative. Charge interpretation to each workflow separately.
- **Ideal** uses the independent author's concise instruction with 1,536 thinking tokens. This estimates what better wording could achieve. Authoring cost is excluded.

Allow 512 additional output tokens on each call. Rotate the three independent groups and alternate both solver orders. Count a normal stop and exact case-sensitive text after stripping outer whitespace as success. Count an invalid, truncated or clarification-only handoff as a failure for both branches. Count wrong answers, formatting and cutoffs separately. Inspect the visible instructions for lost or invented requirements, answer leakage, and surviving distractions. Literal anchor matches are diagnostic only. Measure paired wins and losses, solver input reduction, total request time including interpretation and verified answers per request hour. Never choose a branch per task by its grade.

Hypothesis: distillation improves first answers and reduces solver input. Run both banks even if development fails. Freeze any separate revision before testing it. Require a net gain over direct on each bank, fewer solver tokens, no material fidelity errors and an improvement in verified answers per hour on confirmation before proposing a default. Shorter prompts alone cannot qualify. A loss or tie keeps existing defaults. No speed claim from single attempts.

A formatting miss is an otherwise exact answer wrapped in one pair of quotes, backticks, bold, a plain or JSON code fence, or followed by a single full stop. Keep all other mismatches as wrong or other delivery errors. No partial extraction. The five smoke calls stopped normally and all four answers passed. The smoke is excluded from both splits.
