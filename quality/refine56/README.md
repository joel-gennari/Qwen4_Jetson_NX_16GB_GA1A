# Round 56 · When is another call to Qwen4 worthwhile?

[Frozen protocol](PLAN.md) · [Requests and selection](client.py) · [Rules and repairs](tasks.py) · [Reproducible comparison](../../results/2026-12-15/lab-56/summary.json)

**Keep full history and the original question.** Full history answered all 21 questions across three new project sequences. With a separate model call to select evidence, Qwen4 missed every return to the main project. The extra call also displaced the cached project, even when Qwen4 ultimately selected the whole transcript.

| History | First answers | Median direct follow-up | Through main return | Through side return | Through combined answer | Whole sequence | Verified answers/hour |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Full | 21/21 | 0.636 s | 4.759 s | 5.609 s | 6.465 s | 81.471 s | 309.5 |
| Qwen4 selects | 15/21 | 0.640 s | 82.783 s | 85.687 s | 163.619 s | 238.457 s | 75.5 |

The three “through” columns are medians from the start of the side question. Full history reused the project and processed just 790 fresh tokens for that question. Model selection processed 880 fresh tokens to decide, then 25,813 fresh tokens to answer. Two votes explicitly requested both tasks and one fell back to full history. The final combined question cost another 25,940–25,972 fresh tokens after the intervening selections, versus 32 in the control.

The selector picked the minimum sufficient context once in nine decisions and omitted needed evidence five times. It treated all three questions about LOW and HIGH as independent. Four answers had wrong values and two had invalid formatting. The full-history control kept all six binding rules on the separate changed-rule pairs but answered only three correctly. The model retained one rule and answered none of the six constrained questions correctly. Both answered five of six neutral controls correctly. Availability alone cannot ensure the model follows a rule.

| Issue wording | Verified repairs | Wrong value | Invalid format | Cut off | Total seconds | Verified fixes/hour |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Original | 1/9 | 2 | 1 | 5 | 19.442 | 185.2 |
| Rewrite only | 0/9 | 3 | 0 | 6 | 49.122 | 0 |
| Original plus notes | 2/9 | 1 | 0 | 6 | 54.877 | 131.2 |

Notes recovered a formatting failure on **serial** and preserved the **credit** solve. Rewriting lost credit. Neither improved verified repairs per hour. All 18 preparation calls finished, but **17 of 27 solver replies hit the 64-token ceiling**. These results cannot establish whether notes help at longer budgets or on general coding tasks. Future comparisons should first qualify the output budget on a separate development set.

The [short control](../../results/2026-12-15/lab-56/smoke.json) passed 7/7 while the selector scored 5/7. The 149-call full run peaked at 50.906 °C and retained at least 2,104 MiB available RAM. Both jobs exited successfully. The original boost profile and healthy, idle 32K service were restored after each. No production setting changed.

## Did a longer answer allowance help?

A [separate development repeat](BUDGET.md) raised only the solver ceiling to 384 tokens on the same nine issues. Cutoffs fell from 17 to 5. All 12 newly completed answers failed the required format. **No repair changed from failed to verified.** We did not extract partial answers from invalid replies.

| Issue wording at 384 tokens | Verified repairs | Wrong value | Invalid format | Cut off | Total seconds | Verified fixes/hour |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Original | 1/9 | 2 | 3 | 3 | 44.785 | 80.4 |
| Rewrite only | 0/9 | 3 | 5 | 1 | 73.612 | 0 |
| Original plus notes | 2/9 | 1 | 5 | 1 | 83.524 | 86.2 |

At the longer cap, notes narrowly overtook the longer direct control. Both trailed the original short direct workflow. These are [repeated measurements](../../results/2026-12-15/lab-56/budget.json) on used tasks. The same serial formatting gain accounts for the entire difference. Keep defaults and test constrained delivery on fresh examples before drawing conclusions about task understanding. All 45 extra calls completed under the guard, with a peak of 49.812 °C and a minimum of 2,300 MiB available. The service and profile were restored.

## How to read the results

**History selection.** Both arms used the same 32K boost server in the [one-checkpoint isolation trial](../../jetson/switch55/README.md). The original client transcript stayed intact. Each project began with a fresh 25,000-token input containing Python functions and two constants. A direct follow-up checked the release number. The stock question occupied 800 tokens on its own. We asked a follow-up about the stock, revisited each task and finally requested one value from each. The last turn deliberately needed the original transcript again. No slot save or restore calls were made.

The control kept full history. On three uncertain turns the candidate first asked Qwen4 for a digit identifying which evidence to keep. It saw the current request and short records assembled from known positions in the synthetic user messages. The project record included the release and two settings. The stock record included the quantities. Choosing a single record retained its supporting excerpt and the paired reply. The model received no expected answer or score. A clear continuation used the same view as the preceding turn. Both arms received the full transcript for the final combined question. The [short smoke](../../results/2026-12-15/lab-56/smoke.json) and its repeat are excluded from the three matched pairs.

**Evidence versus answer.** The minimal route is the smallest sufficient set of records. Full history can keep all required evidence without selecting a minimal route. To detect accidental success without evidence, a second test paired six identical last questions with neutral and binding earlier messages. Each pair requires two different digits. We count the number of pairs with both answers correct separately from how many rules remained available to the solver. These synthetic records have known boundaries. A real Cline turn can [mix a tool result with the next prompt](../cline55/README.md). No history selection was applied to real clients.

**Configuration repairs.** Nine new issues use fixed callers with linear, floor division or modular arithmetic. The solver supplies two integer settings as JSON. We reject malformed values including booleans and enforce the caller's domain, then compare the output against an independent reference for every input from 1 to 100. One failure costs the entire repair. Only handwritten functions run. The two assisted arms each generate their own interpretation in up to 128 tokens. One replaces only the issue description. The other keeps the original and labels the extra text as untrusted notes. The caller, fixed inputs and rules stay verbatim. All solvers get up to 64 tokens. Only the grades and request measurements survive, so we cannot attribute an error to a particular phrase in a rewrite.

**Counting time.** All calls used greedy decoding, seed 1, thinking off and the coding route. Each history run started cold and allowed subsequent prefix reuse. All short rule and repair calls were cold. A one-digit grammar and intentional one-token stops apply to routing and the first four history answers, including the paired rule questions. A return requires a normal stop and the exact pair of JSON integers within 48 tokens. Detour time starts before preparing the stock request view. Whole-run time includes initial processing, every selection and answer call, cache misses, token checks and grading. Divide verified answers or repairs by the corresponding summed hours. These task counts measure this workload only. No Check task, specialist, retry, execution of model code or user decision was involved. Timings exclude server startup, fitting synthetic padding, file transfer and manual verification.

## Reproduce

From the project root, verify the frozen sources and recompute the comparison from the [full measurements](../../results/2026-12-15/lab-56/full.json). No model is required.

```sh
d=results/2026-12-15/lab-56
shasum -a 256 -c "$d/frozen.sha256" "$d/budget.sha256"
python3 -B -m unittest discover -s quality/refine56
python3 -B -m quality.refine56.report | diff - "$d/summary.json"
python3 -B -m quality.refine56.report --budget | diff - "$d/budget-summary.json"
```

For a development rerun follow the [isolated procedure](../../jetson/switch55/README.md), substituting `python3 -B -m quality.refine56.prepare "$work/batch"`. Start with a fresh private directory for `--smoke`. Require successful control answers and verify the guard, loaded libraries, cleanup, service restoration and lock before attempting a full run in another fresh directory. The smoke flag indicates the control passed and the comparison completed. A candidate may still lose answers. Keep logs and any temporary files private. These tasks are used.
