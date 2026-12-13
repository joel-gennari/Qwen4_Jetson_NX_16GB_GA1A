# Jetson and Claude on the same Python prompts

**Ten tasks had fresh sessions on all three systems.** We sent identical user prompts drawn from [OpenAI HumanEval](https://github.com/openai/human-eval/tree/b9453e8f1865df0a0057a1383767caa400acfbcf) and scored every answer against the same [local checks](../public32/README.md). Full credit requires every case, unchanged inputs and a function alone, optionally fenced. No retries, test feedback or manual code fixes.

| Workflow | As delivered, matched 10 | Code alone, matched 10 | As delivered, all 12 |
| --- | ---: | ---: | ---: |
| Qwen4 IQ1_M · Short | 8 | 8 | 10 |
| Qwen4 · Check task + Short | 8 | 8 | 10 |
| Qwen4 · above plus six preselected Short reviews | 9 | 9 | 11 |
| Claude Sonnet 5 · Medium | 9 | 10 | 11* |
| Claude Opus 5 · Medium | 7 | 9 | 8 |

\* Sonnet 40 and 68 retained a previous, unrelated task in the web chat. We kept their first responses, excluded both IDs across models in the matched columns and verified empty sessions thereafter. The remaining IDs are 18, 59, 109, 114, 119, 124, 129, 147, 154 and 158.

- **Qwen** missed prime factors and exact date formatting. One date check hit its token limit before answering. On 11 completed checks the answers were byte-identical to ordinary Short. Reviewing six fixed IDs corrected factorization. The [Jetson report](../public32/README.md) separates calls, timings, errors and cutoffs.
- **Claude** used the incognito web interface, default Medium effort and one submission per task. We copied only final responses. Sonnet 147 and Opus 40, 154 and 158 added prose. Their single fenced functions passed in a separate diagnostic. Opus 124 accepted a leading space forbidden by our strict date format.
- These are selected public problems, potentially seen during training. The web app controls its own system instructions, tools and budgets. A reviewed Qwen answer uses additional requests. One task changes the matched result by ten percentage points. These results cannot establish a ranking, an official HumanEval score or performance on unfamiliar repositories.

## Verify

[Private-response grades and hashes](../../results/2026-12-13/lab-32-compare/grades.json) and [Jetson totals](../../results/2026-12-13/lab-32/summary.json) can be checked with `python3 -B -m unittest discover -s quality/comparison32`. To replicate, follow the [pinned prompt preparation](../public32/README.md#repeat-with-a-new-private-run). Start an empty chat per prompt. Save each complete Markdown answer privately as `sonnet18.private`, `opus18.private` and so on, with LF line endings. Inspect all functions manually before running `python3 -B -m quality.comparison32.score --reviewed "$work"` on a Mac with the restricted worker. Keep raw responses outside Git. No private project content or grading cases were sent to either provider.
