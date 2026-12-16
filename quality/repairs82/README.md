# Round 82 · When should the worker turn thinking on?

**Use 512 thinking tokens on the first repair after a trusted rejection.** This applies to new verified steps starting with thinking Off and a total limit of at least 2,048 tokens. [Settings and opt-out](../../ga1a_worker/README.md#thinking-after-a-verified-failure) preserve the original attempt limits. Plans already using the standard 512 keep that budget.

## What changed

On [12 synthetic Python functions](cases.py), the model fixed nine on its first repair with thinking. That includes all six it fixed with thinking Off. Two gains came from avoiding invalid output or an unsupported import. The other was a FIFO cache repair. Waiting until two distinct proposals failed the same check recovered two of the three eligible Off misses, bringing the total to eight. These totals compare one repair and a narrowly defined retry policy. Jobs that fail a different check may have further work left.

| Comparison | Control | Alternative | Total call time by arm |
| --- | --- | --- | --- |
| First repair after a seeded failure | Off 6/12 | 512 **9/12** | 46.116 s / 175.685 s |
| Same error after an Off repair | Off 0/3 | 512 **2/3** | 11.403 s / 49.127 s |
| Eight other tasks with two failures supplied | Off 5/8 | 512 **7/8** | 26.925 s / 80.682 s |
| Same error after a 512 repair | 512 3/3 | 1,024 3/3 | 46.885 s / 56.405 s |

The [first comparison](PLAN.md) held back the regression examples. The [eight extra tasks](STALLED.md) each used two different hand-written proposals that failed the same example. They measure recovery given a stall. They cannot tell us how often Qwen4 would stall. The [larger budget test](HIGHER.md) reused three selected misses. It gave no evidence for raising the standard budget. The rows overlap and should be reported separately. These are small function repairs on one model.

**Checking only the reported bug would have accepted a regression.** One Off repair fixed a relative path but broke absolute paths. On the separate calendar task both budgets fixed the reported example. Off broke empty input and 512 broke negative days. The grader rejected both and the worker blocked the 512 proposal on replay. The [results](../../results/2026-12-16/lab-82/summary.json) count previously passing examples lost against the seeded faulty function. Delivery failures are separate.

## Verification

We used the worker at `42dd291`, boost72, one 32K slot, greedy decoding and 2,048 total tokens including thinking. Each pair used identical messages and alternated which budget ran first across tasks. Timings cover the calls including preparation and exclude fixture setup and separate grading. We checked the reasoning signal and reviewed the returned functions before using the [restricted grader](../grade.py). No edits or additional hints were supplied.

The [report](report.py) replayed the reviewed 512 responses for all 12 initial repairs and eight forced stalls through the updated worker. All outcomes agreed with the grader. Failed targets stayed blank. A [live confirmation](confirm.py) used the updated worker, one supplied FIFO fault and one actual model call. The worker selected 512, the server reported reasoning and the repair passed. This repeated case adds no new solve.

## Recheck

From the repository root, run the local checks without a server. Use fresh directories under a private parent outside Git for the last two commands.

```sh
python3 -B -m unittest discover -s ga1a_worker
python3 -B -m unittest discover -s quality/repairs82
python3 -B -m quality.repairs82.trial "$D/pairs" 0
python3 -B -m quality.repairs82.stalled "$D/stalled" 0
```

For live reproduction follow the [device procedure](../../AGENTS.md#run-jetson-experiments-safely) and [guarded relay](../freight80/README.md#live-protocol). Use new directories and replace zero with the relay port. Verify the [first](frozen.sha256), [stall](stalls.sha256) and [higher](higher.sha256) manifests. Keep all responses, queue files and logs private. Review each proposal before scoring, reusing or replaying it. Only grade reviewed synthetic functions with the restricted grader.

Run [score](score.py) on the pairs directory before using [trial](trial.py) with `--reviewed-pairs` for retries or [higher](higher.py) for selected misses. Use `--stalled` to score the separate [stall bank](stalls.py). The report expects sibling directories named `pairs`, `retry`, `stalled` and `higher`, guard files `guard.csv` and `exit`, and live confirmation output in `confirmed.json`. Confirmation waits for a human review of the private candidate and its SHA-256 digest in the adjacent `reviewed` file before grading.
