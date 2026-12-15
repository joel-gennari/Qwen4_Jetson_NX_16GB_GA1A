# Scheduling and loading operation descriptions

## Scheduling

Six new [instances](questions.py) reuse a single-machine scheduling question format from [Round 35](../stock35/README.md) with different input data. The local grader enumerates orders independently. Compare one direct answer to one bounded tool call on each. Alternate which goes first. Both arms use the same question, 512 reasoning tokens and 3,072 total with no retries. Require a complete JSON integer array with the correct values in order. Count invalid operations, extra prose, formatting errors and cutoffs as misses. Require a strict gain without losing a solve to recommend the tool on this task family. These questions cannot establish general scheduling performance. Preserve opt-in use regardless.

Use the [Round 74 guard and measurement procedure](../tools74/PLAN.md) on idle boost72. Supply only synthetic questions and selected descriptions to inference. Keep labels off the device. Retain no model answers or reasoning in Git. Disable the tool by omitting the explicit request.
