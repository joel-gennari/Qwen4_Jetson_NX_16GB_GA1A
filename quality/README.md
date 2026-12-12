# Thinking comparison · 2026-12-12

See the [three-language repair study](repairs/README.md) for the later budget comparison.

Before the paired run, two agents wrote three synthetic problems and 38 checks. Neither the examples nor expected results go to Qwen. Primary outcome is the number of fully solved tasks, with passing cases per task, mutation errors, wall time and generated tokens reported separately. A case is not a separate model trial. Do not treat a higher token count as better code.

- [Allocation](inventory.py) tests stock reservation, expiry, atomic failure, stable priority and validation.
- [Crystal search and simultaneous moves](game.py) test state tracking, gates, cancellations and cycles.
- Use the same 32K T7 profile and greedy seed 1 for both conditions. Alternate order between tasks. Disable prompt cache. Each call has a total ceiling of 3,072 generated tokens. Thinking on requests up to 1,536 reasoning tokens within that ceiling. Check the separate reasoning field rather than trusting the request flag. Do not save reasoning. Include cutoffs and errors.
- Only the synthetic functions in this suite are for execution. Grade plain Python or a single Python fence. Reject imports, unsupported methods and top-level statements. Execute each candidate separately on the Mac using sandbox-exec, isolated Python, a minimal builtin set, no network or filesystem writes, no child processes, two CPU seconds and a four-second wall timeout. Each case gets fresh arguments and checks for mutation. Treat a sandbox or grading failure separately from an incorrect algorithm. No project files are inputs. This is a dedicated test harness for short synthetic functions, not a general executor for arbitrary code.
- With an idle local server run `python -B quality/compare.py --probe`, check modes, then `python -B quality/compare.py` on the Jetson under the monitor. On the Mac run `python3 -B quality/test_grade.py`, review the final functions and run `python3 -B quality/score.py PATH_TO_ANSWERS`. This is a small exploratory comparison, one response per task per condition.

### Generation rate versus time to answer

| Mode | Total generated tokens | Generation tokens/s | Tokens/s including request time | Mean wait |
| --- | ---: | ---: | ---: | ---: |
| Off | 1,989 | 45.11 | 40.86 | 16.2 s |
| On | 6,196 | 37.06 | 36.08 | 57.2 s |

Run `python3 -B quality/rates.py` to reproduce this table. The [calculator](rates.py) divides total tokens by summed generation time, reconstructing each duration from its token count and the recorded rate rounded to three decimal places. Counts include reasoning tokens. The final answers alone have no separately measured rate. Each paired prompt used the same 3,072-token ceiling. The [45.03 sustained result](../results/2026-12-12/lab-07/summary.tsv) comes from a separate timing suite.

### Interpreting imports

The primary harness follows the requested no-import constraint. After seeing imports in the two game answers, we also checked how the algorithms would behave with those dependencies available. For this secondary check only, the AST transformer substitutes a no-op for plain imports of deque and defaultdict from collections and pre-binds those standard types. It does not repair any application logic. All other import handling is unchanged. The paired tables use [score.py](score.py) with and without `--collections-check`. The primary result includes answers rejected at the import gate, which did not run in that condition. The secondary outcome separates that formatting and dependency issue from algorithmic behavior.

## Results on 32K T7

**All three answers with thinking passed their complete test sets. None of the three without it did.** Switching on thinking added about 41 seconds per answer on average. The comparison used one answer per mode on each of three original questions. More checks on an answer improve defect detection but do not increase the number of independent questions.

| Function | Off, strict | Off, tools supplied | On, both | Off seconds | On seconds |
| --- | ---: | ---: | ---: | ---: | ---: |
| Allocate inventory | 10/16 | 10/16 | 16/16 | 17.52 | 55.26 |
| Collect crystals | Import rejected | 0/12 | 12/12 | 15.73 | 55.33 |
| Resolve simultaneous moves | Import rejected | 9/10 | 10/10 | 15.43 | 61.15 |
| Total | 10/38 | 19/38 | 38/38 | 48.68 | 171.73 |

The strict total gives no credit for inputs behind a rejected import. Those 22 inputs did not execute in that arm. The diagnostic allowed the two reviewed tools. This made the difference in functional behavior clearer. All six requests stopped normally. Thinking increased total generated tokens from 1,989 to 6,196 and wall time by 3.53×. Times include the initial prompt and final answer. Only final functions and measurement metadata are kept.

- Inventory without thinking subtracted from available stock before establishing that every item could be filled. It also double-counted stock in the remaining quantity. The thinking version checked supply first and returned the actual balances.
- In the puzzle, the first draft read the switch bit from an enclosing scope before assigning it. It raised NameError on every diagnostic input. Its stack-style traversal would also be a concern for shortest paths.
- For movement, the first draft looked for a two-unit displacement when checking swaps. Each legal proposal moves at most one step. The thinking version compared both destinations directly.

See [mode verification](../results/2026-12-12/lab-07/quality/probe.jsonl), [final answers](../results/2026-12-12/lab-07/quality/answers.jsonl), [strict results](../results/2026-12-12/lab-07/quality/strict.jsonl) and [diagnostic results](../results/2026-12-12/lab-07/quality/diagnostic.jsonl).

### Fresh inputs for the same six functions

After the paired run, two agents generated further fixtures without seeing the model outputs. The [inventory reference](stock_more.py) used individual units. The [game references](game_more.py) compared reachable state layers and feasible simultaneous moves. Each generator checked its reference against the original fixtures. Run `python3 -B quality/stress.py PATH_TO_ANSWERS` to reuse the diagnostic rule for the two standard-library tools.

| Function | Off | Thinking on |
| --- | ---: | ---: |
| Inventory | 18/120 | 120/120 |
| Crystal search | 0/120 | 120/120 |
| Simultaneous movement | 96/120 | 120/120 |
| Total | 114/360 | 360/360 |

[Recorded outcomes](../results/2026-12-12/lab-07/quality/stress.jsonl) include generator output digests and individual result codes. Repeated failures count repeatedly here. The uninitialized switch bit alone accounts for 120 failures. The sample still represents three programming questions and six answers. It gives no general success probability for new projects or languages.
