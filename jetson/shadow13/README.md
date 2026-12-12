# Presence-aware draft diagnostic

**Hypothesis.** Applying the verifier's presence penalty to each DFlash2 candidate may recover enough currently rejected proposals to justify a live comparison. Keep the depth-four draft, its original greedy choices, five-position CUDA path, target sampling and emitted tokens unchanged. This probe measures opportunities only. Do not use its timings as performance evidence.

The private common library copies the selected lattice row for each draft position on the same server thread. The r6 coding route clears the drafter's prompt. Instead of reconstructing a prefix from it, the observer reads the target sampler's own previous-token ring immediately before each accept. The pinned sampler pushes every accepted token into this ring alongside the penalty chain. Earlier accepted positions in this round are therefore already present. Check the effective greedy sampler and require a 64-token window, adequate ring capacity, presence 1.5, repeat 1 and frequency 0. Skip scoring terminal choices. Reject unrecognized configurations, malformed rows and raw winners different from the actual draft.

Compare only up to the first different choice in each round because a new predecessor would change the remaining lattice rows. Count each such difference as recovered, lost or neither according to the unchanged verifier. Charge a loss for the entire remaining accepted prefix (`lost_prefix`, including the first loss), credit a recovery for one position only. `checked` includes a terminal choice if reached. Require exact agreement with server proposals and accepted totals. **Stop** unless summed recoveries exceed summed lost prefixes separately on stock/tiles/sphere and calendar/runsort/quota. Passing only warrants another isolated test. No speed, quality or future-token gain follows from this arithmetic alone.

## Procedure

Run `python3 -B -m unittest discover -s jetson/shadow13` locally. Follow [the isolation procedure](../../ROUND7.md). Use an idle boost server and a fresh private directory directly under the Jetson runtime root. Copy `run`, `client.py`, `patch.py`, `shadow.hpp`, the current [compare.py](../round11/compare.py), [pairs.py](../round12/pairs.py) and [isolate](../round12/isolate) side by side. Require the previously qualified five-position backend in `dot-experiment/five12/five`. From the runtime root, launch `bash shadow13/run FRESH_OUTPUT` detached with redirected logs.

The wrapper checks the active profile and library hashes, pauses idle chat under lock, guards compilation and one six-task model run, and restores chat on exit. Confirm all exit files, both telemetry traces, unchanged profile, restored health and SSH. Collect only aggregate `counts.jsonl`, telemetry, exit codes and hashes. Leave private server logs, generated sources and libraries outside Git. Discard the private build to retire the observer.

## Decision · 12 December 2026

[Six uncached requests](../../results/2026-12-12/lab-13/shadow/counts.jsonl) produced zero invalid rounds. Nominal recoveries fell short of the conservative cost of breaking existing accepted sequences on **both** sets. Keep the original selector. This does not test other penalty strengths or score calibration. A changed choice could also change all later predictions.

| Trio | Rounds | Accepted / proposed | Recoverable choices | Broken prefixes | Accepted tokens in those prefixes |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original | 777 | 2,322 / 3,108 | 28 | 30 | 63 |
| Newer | 820 | 2,129 / 3,280 | 46 | 33 | 69 |
