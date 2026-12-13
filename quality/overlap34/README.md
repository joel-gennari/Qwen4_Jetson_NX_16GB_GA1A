# Draft while asking on the Orin NX

**Confirming a proposal saved about three seconds per answer with a three-second decision delay.** Drafting now starts automatically in [Check task](../../chat/CHECK_TASK.md) when Qwen proposes a rule with standard decoding and batching. The longest tested delay for changing direction was **2.52 seconds extra**. Drafts stay private until the user confirms. Changing the rule restarts from the original prompt with cache reuse requested.

## What we measured

[Four new Python tasks](problems.py) had conflicting requirements. Both [planners](plan_client.py) caught all four and left six clear controls alone. The proposal planner chose the second rule in all four conflicts. We measured both choices rather than inferring the odds of guessing correctly. In the [previous test](../draft33/README.md) it also questioned one clear instruction.

| Four tasks per row | Wait after decision, total | Solved |
| --- | ---: | ---: |
| Wait to start, proposed rule | 19.49 s | 4/4 |
| Draft while awaiting confirmation | 7.40 s | 4/4 |
| Wait to start, opposite rule | 18.62 s | 4/4 |
| Draft then change direction | 18.94 s | 4/4 |
| Discard a finished draft, restart with corrected rule | 17.84 s | 4/4 |
| Include the finished draft for possible reuse | 16.95 s | 4/4 |

[All 24 answers](../../results/2026-12-13/lab-34/run.json) passed every check, with 7,998 cases per row. The same four problems recur, so this is four independent tasks. With three seconds to confirm, the Jetson can overlap up to three seconds of work. A three-minute response could save three minutes only if the user takes at least that long to confirm and the draft is correct. We did not test three-minute responses.

The [timed driver](answer_client.py) replays the inspected decision into the real chat helper, starts the first answer cold and permits reuse within the trial. The early answer reaches the user all at once after approval and completion. There was no provisional publication. Changed instructions arrived at 0.5, 1.5, 3 and 4 seconds. The last draft had already finished. Maximum extra wait on these short corrections was 0.435 s. Times include helper work after the decision, excluding grading and browser transport.

**Including planning**, the four conflict checks took 25.97 s normally and 30.51 s with proposals. Combining these measured times with both decisions per task gives an [estimated 111.07 s waiting vs 108.39 s drafting](../../results/2026-12-13/lab-34/summary.json) for a 50/50 mix. The check is counted twice per conflict, once for each outcome. This estimate excludes the six clear controls, whose checks took 38.50 vs 35.35 s.

## Changing direction

[Three paired stress tests](../../results/2026-12-13/lab-34/stress.json) ran the real planner cold, then used warm inputs. Both arms received the opposite instruction 0.5 s after the question. Every final code was correct and the original data stayed intact.

| Answer input tokens | Wait before drafting | Start early | Extra wait after change | Time to cancel |
| ---: | ---: | ---: | ---: | ---: |
| 989 | 3.14 s | 5.39 s | 2.25 s | 2.08 s |
| 1,939 | 3.98 s | 6.50 s | 2.52 s | 2.34 s |
| 2,989 | 4.42 s | 4.98 s | 0.56 s | 2.69 s |

Cancellation is cooperative. The helper checks for cancellation as stream events arrive. A change during input processing can wait for the next event. The final pair reused more tokens after cancellation (2,867 vs 2,061), offsetting some of that delay. The observed range is no guarantee on larger inputs.

The [original one-second limit](PLAN.md) failed on two pairs. After seeing the delay, the project owner prioritized overlapping longer user decisions over this limit. We enabled automatic drafting on that basis. The separate switch is gone. Disable Check task to skip the workflow. Other decoding modes and adaptive batching still wait for clarification.

**Reusing rejected code stays experimental.** Passing the complete draft as untrusted reference material saved 0.90 s across four changes, but helped only two and added 2.18 s on shipping. This small result does not establish that including the rejected logic is safe for other tasks. Normal chat reuses the shared input prefix where possible and keeps rejected text out of the next prompt. No draft directory is needed.

## Replay

The [frozen plan](PLAN.md) and [cancellation plan](STRESS.md) cover one unchanged 32K boost server, 256 thinking tokens per check, 512 per answer and greedy seed 1. Live guards reported at most 51.406 °C and at least 1,957 MiB available. The same profile and healthy idle process were verified after each run. Visible responses stayed outside Git. We inspected the functions before using the restricted Mac worker.

```sh
# Use the historical checkout at 13b5381 for the frozen server hash.
out=results/2026-12-13/lab-34
shasum -a 256 -c "$out/frozen.sha256" "$out/stress.sha256"
python3 -B -m quality.overlap34.report | diff - "$out/summary.json"
python3 -B -m unittest discover -s quality/overlap34
```

For a private repeat use [the same guarded layout](../draft33/README.md#scope-and-replay) in three fresh directories. Copy problems.py plus each of plan_client.py, answer_client.py and stress_client.py in turn as client.py. Answer and stress clients need the chat modules, scope.py, retrieval.py, semantic.py and project_memory.py together. Review plans before supplying rules.private to the second driver. [rules.py](rules.py) assumes the four reviewed second choices from this study. Reassess them on any new run. Preserve exit files and guards. Only after reviewing all candidates run `python3 -B -m quality.overlap34.report --reviewed PLAN_DIR ANSWER_DIR` in the source checkout. The stress run records exact ID checks separately.
