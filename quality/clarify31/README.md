# Round 31 · Should Qwen ask before answering?

**Use [Check task](../../chat/README.md#check-task) when a choice matters.** On this set, getting the missing rule from the user accounted for all five extra repairs. Keep the switch off for routine work. The extra thinking step alone cannot reveal which policy a client wants.

## What happened on the Jetson

| Workflow | Conflicting | Clear | Passed all 82 | Wrong / format / cutoff | Model and grading | Fixes/hour |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Short answer | 1/6 | 5/6 | 6/12 | 5 / 1 / 0 | 187.56 s | 115 |
| Check task, user response if asked, Short answer | 6/6 | 5/6 | 11/12 | 1 / 0 / 0 | 252.08 s | 157 |

[Paired results](../../results/2026-12-13/lab-31/summary.json) include all requests and automated grades for each workflow, including failures. They exclude setup, text inspection and the simulated user's reading and response time. The slower workflow would lose its rate advantage if those extra human interactions took about 92 seconds in total, or 7.6 seconds per reviewed task. No original solve was lost. The failures changed from one format violation and five wrong answers to one wrong answer. All 43 calls showed a reasoning signal, including the seven cold repeats. Pooled generation was 29.94 and 31.49 tokens/s on the two workflows.

These are 12 new, synthetic Python repairs with a single return line, a fixed caller and one attempt per condition. The conflicts explicitly named alternatives. Real ambiguities may be much harder to detect. Scoring the unclarified answer against the client's predetermined preference penalizes a reasonable choice of the other policy. The comparison measures the benefit of obtaining more information. It cannot establish a gain in general reasoning.

## How the task check works

The original user message, separate fixed data, any files, notes and earlier conversation are the common prefix. The check adds [instructions](../../chat/clarification.py) at the end. The helper displays a goal, intended approach and at most one question. The user can edit the draft, answer a question or add a correction before proceeding. The second call uses the original input and only the user's clarification. Generated summaries and hidden reasoning never enter the answer request. The user must state the rule clearly enough to stand on its own.

[Reviewing all 12 plans](FIDELITY.md) found a useful question on every explicit conflict and one question on a clear control. All 12 outputs parsed. The sensor plan interpreted k as a threshold on the count. The intended threshold applied to each reading. The scripted response on clear tasks simply reiterated the original requirements. The resulting code failed. Even a clear-looking plan deserves review.

## What did caching buy?

The 12 checks cost 111.95 seconds, with a median of 8.48 seconds. The confirmed answers took 139.44 seconds plus 0.70 seconds of grading. The 12 short answer prompts were 179–218 tokens. Each reused just 13 tokens. Reading them took 13.54 seconds total compared with 15.50 seconds without reuse. Every cached answer matched the corresponding fresh answer by hash. Use the original cold answer for the five unchanged prompts and an extra fresh replay for the seven with a user response. Replays ran after the cached answers and are excluded from the workflow totals. This is a diagnostic, with no general speed claim.

The [3K pilot](CACHE.md) covered 2,061 of 3,092 tokens and fell short of the 90% target. Only that pilot stopped before the cold repeat. The [22K trial](LONG.md) used the real helper with 44,032 bytes of synthetic data. Both checks requested a depot choice, waited for the simulated user, preserved the data and returned the intended integer. The first long preflight stopped on an existing connection before inference. Rechecked idle state and used a new directory.

| Live synthetic depot lookup | Input reused | Prompt processing | Answer call |
| --- | ---: | ---: | ---: |
| After checking the task | 21,517 of 22,092 | 2.39 s | 3.23 s |
| Same user decision given up front, uncached | 0 of 22,092 | 60.84 s | 61.66 s |

The 67.06-second first call brings the two calls to **70.29 seconds**. The cold replay answered correctly too. The cache avoided most of the second read. It cannot remove the first read, planning, user response time or answer generation. This one pair used repetitive filler and ordinary drafting. No model settings changed.

## Separate sensor follow-up

After seeing the plan, we [replayed the remaining failure](followup.py) with an explicit clarification that k applies to individual readings. It passed all 82 checks in 18.58 seconds with grading. This question was selected after seeing results, so the primary score stays 11/12. [Diagnostic measurements](../../results/2026-12-13/lab-31/diagnostics.json)

## Method and reproduction

The [plan](PLAN.md), [input descriptions](issues.py), [expected outcomes](cases.py) and [client](client.py) were fixed before generation. All requests used the same idle 32K boost process, ordinary edit routing, drafting, standard batching, greedy sampling and seed 1. The check used 256 thinking tokens within 768 total. Both answer conditions used Short, 512 within 3,072. Baselines and checks began uncached. The browser also allows an already-cached conversation for the check. The order of baseline versus check workflow alternated within each group. Each solve required a normal stop, one valid patch and all 42 function and 40 caller tests in the restricted worker, including integer precision boundaries.

Follow the [Jetson safeguards](../../AGENTS.md#run-jetson-experiments-safely). For a private replay, use a fresh directory per job under the runtime, a copy of [run](../review27/run), [transport.py](../review27/client.py), [clarification.py](../../chat/clarification.py) and issues.py. Name the selected driver client.py. For additional diagnostics include the main client.py as short.py. For [check_live.py](check_live.py), include the [helper dependencies](../../chat/REVIEW.md) and a size file containing 3000 or 22000. For [followup.py](followup.py) use only the sensor case. Hash all transferred files and verify them before using the guarded detached launch. Check dispatch, one-second guard, exit, mapped libraries, service identity, lock and health after each. End the test client for rollback.

Keep private outputs outside Git. After manually reviewing the synthetic outputs, use the Mac grader below. The first command expects the main private directory. The second expects a parent with pilot, long and followup subdirectories. Keep generated code, logs and raw summaries private. Do not use these tasks for independent confirmation.

```sh
python3 -B -m quality.clarify31.report --reviewed "$work/main"
python3 -B -m quality.clarify31.diagnostics "$work"
```

Public replay uses the [sanitized grades](../../results/2026-12-13/lab-31/run.json) without running the model or generated code.

```sh
out=results/2026-12-13/lab-31
shasum -a 256 -c "$out/frozen.sha256" "$out/helper.sha256" "$out/long.sha256"
python3 -B -m quality.clarify31.report | diff - "$out/summary.json"
python3 -B -m unittest discover -s quality/clarify31
```
