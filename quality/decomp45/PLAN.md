# Round 45 · Can Qwen4 decompose its own work? · 14 December 2026

Freeze new synthetic Python project snapshots, hidden tests, instructions and grading before answers. A separate author prepares the tasks and oracles. Include explicit rules and conventions recoverable from the caller or configuration. No hidden user preference. Supply the same original task and [function restrictions](../public32/prepare.py) every time. Score one function per project, no file discovery or live project edits. All first attempts count, no selection by test score.

| Arm | Intervention |
| --- | --- |
| A | Ordinary Short answer on boost |
| B | Current Check task planner and parser. On a question only, reiterate the existing requirements. Block an invalid plan. Keep the generated summary out of the answer. |
| C | Qwen4 prepares a short task-specific decomposition. A separate Short answer receives it as untrusted reference after the original request. |
| D | A separate Codex agent prepares decompositions with the same instructions. Same Qwen4 solver and reference format as C. |
| E | Another Codex agent writes one answer directly from each original request. |

The two Codex agents see the requests only, with no test access, tools for solving, answer feedback or cross-arm results. They work in batches. Record hashes and elapsed preparation time separately where available. Their context, model budgets and runtime differ. No price or matched speed claim. Freeze plans and answers before grading. Keep raw generations outside Git.

One live guarded client on idle 32K boost. Greedy seed 1, ordinary drafting, 512 thinking within 3,072 total for coding. B uses 256 within 768 for planning and allows answer cache reuse. C uses 512 within 1,024 for planning. Cold inputs elsewhere, including both C and D answers. Rotate A–D start positions by task. In C and D an empty, overlong or unfinished plan blocks coding. Preserve the original request. Store only visible text privately and record the thinking signal. No retry for malformed outputs.

Primary outcome is projects passing every frozen check in the [restricted Mac grader](../README.md) after text review, requiring a normal stop, one function and unchanged inputs. Report gains AND losses vs A, per-group outcomes, deficits vs D and E, format failures, cutoffs, extra requests, wall and grading times. Distinguish unmeasured external costs. Call C promising with at least two net new solves vs A and no net decline on explicit tasks. Within one solve of D or E on this set counts as close descriptively, never as evidence of equivalence. Independently replicate before changing defaults. Follow up on failures with separate frozen comparisons and label any reused tasks as development.

Guard the live client each second at 75 °C or below 1,200 MiB available. Rollback ends only the experiment client. Leave the service, profile and browser settings untouched. Verify hashes, process, slot and health on return.
