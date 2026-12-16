# Round 81 · Why the double-crate repair stalled

## What happened

The released [Lunar Freight rules](../../examples/lunar-freight/rules.js) already enforce the single-crate rule. The [Round 80 test](../freight80/FAULTS.md) deliberately removed the occupied-destination check in disposable proposals. A push could then put both crates on the same square.

Both saved jobs and the [original harness](../freight80/faults.py) used **thinking Off**. The generic diagnostic led to an edit to win detection. With the player, crates and direction supplied, the model changed whitespace alone. Neither repair checked the destination for another crate. Both repeated the same verifier failure. The test fixture had consumed the first reservation, so one live repair was enough to trigger the repeated-check stop. Two reservations remained under the four-attempt cap. A cap specifies a maximum.

## Does thinking help?

With [fixed inputs](frozen.sha256), a 5,120-token total limit, alternating order, greedy sampling and boost72 on a single 32K slot, we compared the first repair of each broken proposal. The model saw the same task, faulty file and automatic diagnostic in each pair. We checked the reasoning signal without recording reasoning text.

| Fault | Off | 512 thinking tokens |
| --- | --- | --- |
| Two crates overlap | Failed | Passed |
| Player walks through a wall | Failed | Passed |
| Crate goes through a wall | Passed | Passed |
| Push mutates the previous state | Passed | Passed |
| Up moves down | Passed | Passed |
| Premature victory | Failed a different check | Passed |
| Unknown direction moves player | Passed | Passed |
| Move counter increases twice | Passed | Passed |
| Play continues after victory | Passed | Passed |
| **Verified first repairs** | **6/9** | **9/9** |
| Elapsed including fixture and checks | 144.68 s | 216.61 s |

The first, eighth and ninth rows repeat Round 80 cases. The six other defects are new mutations in the same function. This is development evidence from one game. Increasing the budget took longer. It helped with the missing guard on this test, which shows the model can make the correction. It does not establish the model's internal reason for overlooking the bug or the best default for other tasks.

## Repeated failures

The [worker option](../../ga1a_worker/README.md#one-higher-thinking-budget-on-a-repeated-failure) changes only the thinking budget on one otherwise blocked reservation. It requires two distinct proposals failing the same host check IDs. Matching is byte-sensitive, so changing only whitespace can still count as a distinct proposal. Exact duplicates stop. Delivery errors, approval rules, interruption checks and total limits keep their existing behaviour. The field is opt-in.

Only the double push and player passing through a wall qualified. The premature victory attempt changed the failing check, so the normal worker could continue on that evidence. It received no further calls in this comparison.

On the same rejected inputs, **one more Off call recovered 0/2** and **one 512-token escalation recovered 2/2**. Both Off attempts reproduced the rejected source byte for byte. Both escalations passed independent checks. On the double push, the model checked for a second crate at the destination before moving the first. The extra 1,536-token comparison was unnecessary.

A separate **end-to-end confirmation** completed in 37.584 seconds. The fixture consumed reservation one. The first live call used Off and failed the same check. The worker automatically reserved a single 512-token attempt. Qwen4 restored the collision guard and passed both the worker checks and the independent tests. This replay repeats a known defect and adds no new test case. The game in the repository is unchanged.

## Verification and reproduction

The [plan](PLAN.md) predates generation. [Trial](trial.py) creates a private empty target per case. The current [replay](replay.py) injects the latest rejected proposal alone for the extra Off control. The escalation arm injects both failures, allowing the worker to apply its repeat policy. It checks that the resulting model messages are equal before either call. These are fresh queues. No blocked job is reopened. A [confirmation](confirm.py) uses just the initial fault and lets the worker run without operator changes.

For a local check, follow the [browser prerequisites](../freight80/README.md#recheck-locally). From the repository root, choose a new private directory outside Git.

```sh
python3 -B -m unittest discover -s quality/repeat81
python3 -B -m unittest discover -s ga1a_worker
python3 -B -m quality.repeat81.trial NEW_DIRECTORY 0 check
node quality/repeat81/edges.cjs examples/lunar-freight/rules.js
```

Live runs require the [device procedure](../../AGENTS.md#run-jetson-experiments-safely) and [guarded relay](../freight80/README.md#live-protocol). The original first-repair comparison used the worker at `722aa70`. Commit `42dd291` contains the [original inputs](original.sha256) and the repeat policy. Since [Round 82](../repairs82/README.md), this trial explicitly disables first-repair thinking for its Off control. The [current manifest](frozen.sha256) reflects that change. Keep the private directories, rejected proposals, logs and verifier state outside Git. Use a fresh parent with separate paths for each command.

```sh
python3 -B -m quality.repeat81.trial "$D/pairs" "$PORT" pairs > "$D/pairs.jsonl"
python3 -B -m quality.repeat81.replay "$D/replay" "$D/pairs" "$PORT" > "$D/replay.jsonl"
python3 -B -m quality.repeat81.confirm "$D/confirm" "$PORT" > "$D/confirm.jsonl"
```

Review accepted source separately before testing private copies. Each verified result must pass [all legal and blocked moves](../freight80/transitions.cjs) from 10,310 reachable positions, a [four-sector browser playthrough](../freight80/accept.cjs) and [16 extra checks](edges.cjs). The latter cover chain pushes in four directions, reversed crate order, a docked crate, legal pushes and invalid directions on open floor. We added the open-floor probe because the first dry run showed that accidentally moving right on invalid input could look correct when two crates block the right side. The scored mutation moves down and was rejected before the comparison.

Run `node quality/repeat81/edges.cjs REVIEWED_RULES_PATH` and `node quality/freight80/accept.cjs --reviewed-repairs REVIEWED_RULES_PATH` on each reviewed copy. The [report](report.py) expects those outputs as `edges.log` and `accept.log` alongside the reviewed `rules.js` under `$D/reviewed/PHASE/JOB`, plus `guard.csv` and `exit` from the guard. It checks reviewed contents against accepted files, checks failed targets stayed blank and emits [aggregate verdicts](../../results/2026-12-16/lab-81/summary.json).
