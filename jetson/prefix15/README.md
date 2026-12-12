# Expected accepted prefix on the unchanged DFlash2 path

**Hypothesis.** A slightly less likely candidate may lead to a more predictable sequence of proposals. Compare the current greedy four choices with the choices maximizing expected matched prefix length under the auxiliary selector's own softmax. The selector scores have not been calibrated against target decisions. The [failed presence heuristic](../shadow13/README.md) modified individual scores. This pass leaves all scores alone.

At position i and previous candidate p, normalize that score row with a stable unit-temperature softmax q. Compute the following backward from zero continuation value beyond position four.

```text
V(i,p) = max_j q(i,j | p) × (1 + V(i+1,j))
```

The first position uses predecessor zero. Ties favor the original greedy winner. [The diagnostic](prefix.hpp) reads the lattice before the normal draft walk. It keeps four raw and four alternative choices in thread-local memory for one verification round. It checks the raw greedy match up to the first difference. No alternative is proposed to the model. No new GPU operation or weight is introduced.

At the first difference reached by the verifier, credit one position if the alternative matches a rejected choice's target. If the original matched, charge the entire accepted suffix beginning at that position. Count neither if both fail. Skip scoring terminal decisions. Do not score positions past the first difference, since a different predecessor changes subsequent predictions. Reuse [the original parser](../shadow13/client.py) to verify routes and acceptance totals. Require unchanged hashes, prompt and output lengths and draft counts against [the previous six depth-four replies](../../dot-experiment/reuse13/reference.json). Output parity can preserve earlier mistakes.

## Decision

Pool stock, tiles and sphere separately from calendar, runsort and quota. Measure added scoring plus validation time C for each round using the steady clock. This includes the extra greedy walk, excludes log I/O and excludes the unchanged target and draft work. For each trio let N be generated tokens, D be instrumented generation time, and R be one-position recoveries minus lost accepted positions. Charge at least the cost implied by a 50-token/s baseline by capping the available time budget B.

```text
B = min(D − C, 0.020 seconds × N)
screen ratio = ((N + R) × B) / (N × (B + C))
```

**Stop** unless the unrounded ratio reaches 1.01 on each trio. This is a diagnostic screen, conditional on the unchanged path. It cannot predict later rounds or prove throughput. A pass warrants a separate matched, guarded trial with correctness checks.

## Run and restore

Run `python3 -B -m unittest discover -s jetson/prefix15` and `bash -n jetson/prefix15/run` locally. Follow [the Jetson preflight](../../AGENTS.md#run-jetson-experiments-safely) and [isolation](../../ROUND7.md). In a fresh directory directly under the runtime root, place build.py, client.py, prefix.hpp, run and copies of the current [compare.py](../round11/compare.py), [pairs.py](../round12/pairs.py) and [isolate](../round12/isolate). Require sibling shadow13 with the original patch.py, client.py and shadow.hpp and sibling reuse13 with reference.json. The builder imports the earlier script privately and redirects its output to prefix15/lib. Leave previous builds and server defaults untouched.

From the runtime root with idle boost serving, use fresh names.

```sh
umask 077
nohup bash prefix15/run fresh-prefix15 >fresh-prefix15.log 2>&1 </dev/null &
```

The [runner](run) verifies group15/full and guards the private build and one six-task generation pass. It uses loopback 18094, one 32K slot, physical batch 1,024, 512-node graph chunks, greedy seed 1, Q8 DFlash2 depth four, thinking off and no prefix cache. The temporary server log stays in a private shared-memory directory and is removed after the pass. Never collect prompts, answers, scores or token IDs. Review counts.jsonl, guard CSVs, exits and hashes only. The isolation trap restores chat. Check SSH, profile and chat health, then retire the private observer by discarding its build.

## Decision · 12 December 2026

[Reject this scoring rule](../../results/2026-12-12/lab-15/prefix/counts.jsonl). Across 777 original rounds it recovered seven choices at the risk of six accepted positions with 13.10 ms of scoring. Across 820 newer rounds it recovered 12 with 12 positions at risk and 13.76 ms of scoring. The net diagnostic estimates of +0.0106% and −0.0233% both missed 1%. They are estimates from unchanged generation, with no measured speedup. All six reference checks passed. Keep the greedy selector.
