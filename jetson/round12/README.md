# Round 12 · independent selector comparison

Hypothesis — the [shared table](../round11/TRIAL.md) reduces verification cost on unseen new code. Repeat the T7 controls and pair three independent prompts in AB, BA, AB order with identical reloads. A is boost, B adds only shared selectors. One 32K slot, batch 1,024, greedy seed 1, Off, Q8 depth three, 512-node graphs, cache disabled, MAXN at 918 MHz. Stop the guarded isolated process and restore the saved boost server to roll back. No persistent runtime change.

Report old and new long tasks separately. Require ≥1% higher pooled generation, better wall throughput and two faster cases in each trio. Require ≥1,850 MiB available, ≤2% loss on short coding and edits, unchanged old answers, routes, tokens, stops and both old edit trees. Require matching fresh outputs, normal stops, intact syntax on new functions, correct additional edit tree and no lost solves on the three JSON questions. The JSON checks assess Python expressions only. Syntax and parity cannot establish functional correctness. Keep fresh answers out of Git. Never run model output.

## Reproduction

Run the [Mac tests and Jetson checks](../../AGENTS.md) first. Keep raw server logs private. From a fresh directory immediately below the runtime root, use this directory's scripts and a copy of [compare.py](../round11/compare.py) beside pairs.py. The runner checks idle boost, takes the experiment lock, verifies the manifests and restores chat with the lock descriptor closed. The original trial started with sleeping boost. For later stages the shared [isolation script](isolate) also accepts an awake idle server after checking the single slot.

From the runtime root with fresh names and no other work, run the following stages separately. Inspect the verified hashes, dispatch log, per-stage results, guard exits, SSH and restored chat health after each stage.

```sh
umask 077
nohup bash round12/run fresh-model >fresh-model.log 2>&1 </dev/null &
# Only after successful restoration and a new preflight, with fresh probe directories
nohup bash round12/probes fresh-probes down12 verify12 five12 >fresh-probes.log 2>&1 </dev/null &
```

Use `bash jetson/round12/collect fresh-model NEW_LOCAL_DIRECTORY` on the Mac. The [summary](summary.py) checks control hashes against T7, compares fresh reply hashes between arms and scores timings, edit trees and the three simple JSON answers. The first pair also runs six short code and two editing controls and one extra edit. All other pairs run only their assigned long tasks and JSON check.

For the separate CUDA probes copy the inputs specified for [down projections](../../dot-experiment/down12/README.md), [Q4_K](../../dot-experiment/verify12/README.md) and [five positions](../../dot-experiment/five12/README.md) to fresh folders under dot-experiment. Each build and probe runs under its own one-second guard. The wrapper checks exits, build completion, telemetry, empty probe error logs, numerical parity and all timing rows. Discard the isolated directory to roll back. No stock files are replaced.

## Decision · 12 December 2026

**Keep T7.** [All 18 matched pairs](../../results/2026-12-12/lab-12/model/summary.json) produced identical replies and stop reasons. Shared selectors were faster on all six long tasks. The function check on `quota` failed on both builds, so neither cleared the three-function requirement. Both also missed the calendar JSON check and hit the existing groups and bisect cutoffs. Three edit trees matched on both. The original records cannot distinguish an extraction error from invalid syntax or malformed JSON from a wrong value. Subsequent runs record a category without retaining fresh text.

| Pooled workload | Generated tokens per arm | T7 tokens/s | Shared tokens/s | T7 with overhead | Shared with overhead |
| --- | ---: | ---: | ---: | ---: | ---: |
| Three original long tasks | 2,808 | 45.06 | 45.81 | 42.51 | 43.25 |
| Three new long tasks | 2,653 | 41.73 | 42.50 | 39.95 | 40.67 |
| Six short tasks | 1,949 | 43.12 | 43.92 | 38.87 | 39.65 |
| Two original edits | 540 | 60.66 | 60.84 | 43.64 | 43.88 |

Both builds accepted 1,989/2,448 draft tokens on the original long tasks and 1,816/2,502 on the new ones. This lower acceptance helps explain why the newer work is slower. The comparison peaked at 48.88 °C with at least 2,118 MiB available. The original T7 profile and chat were restored.
