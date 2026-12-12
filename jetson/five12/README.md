# Matched depth-four generation

The [five-position kernel test](../../dot-experiment/five12/README.md) aims to make four draft proposals cheaper to verify. Both arms use Q8 DFlash2 depth four, 32K boost settings, batch 1,024, MAXN 918 MHz, one slot, greedy seed 1, thinking off and cache disabled. Compare the round 11 shared library with its five-position fallbacks (A) against its qualified five-position kernels (B). Same controls and independent tasks as [round 12](../round12/README.md) in AB, BA, AB pairs. Each pair gets one old and one newer long creation task. The first also includes six short coding and two editing cases plus a small third edit. Each pair has one separate Python expression check.

Require matching hashes, stops, token counts, draft counts, routes and grading between arms at equal depth. Compare old and new long trios separately. Require ≥1% better pooled generation, higher wall rate and two wins per trio. Require ≥1,850 MiB available, no more than 2% slower short code or edits, three matching edit syntax trees, no lost expression checks or extra cutoffs beyond groups and bisect and parseable long replies. Matching answers and Python syntax cannot certify correctness. Report 50 tokens/s separately for both trios. Measure against depth three separately with functional quality checks before considering deployment.

**Optional second trial.** Only if the kernel passes and either trio remains under 49 tokens/s, test whether rejecting low-confidence proposals saves verification work. Compare the same private five-position build without an explicit threshold (A) and with `--spec-draft-p-min 0.35` (B), using a separate output folder and the same matched pairs. Check that proposal counts actually change. Different outputs are possible. Apply the same speed and quality screen, reporting any changes in hashes or lengths for review instead of requiring exact equality. Keep this exploratory until independently graded.

## Run and recover

Run `python3 -B -m unittest discover -s jetson/five12` first. Copy run, trial.py, trace, [current compare.py](../round11/compare.py), [pairs.py](../round12/pairs.py) and [isolate](../round12/isolate) into a fresh runtime directory. The preflight requires the depth-aware compare.py beside the client. Verify [preflight](../../AGENTS.md#run-jetson-experiments-safely), including an idle boost server. Launch from the Jetson runtime root with a new name. For example, use `nohup bash five12/run test-five kernel >test-five.log 2>&1 </dev/null &`. The optional mode is `confidence`. Run the dispatch check separately using `nohup bash five12/trace trace-five >trace-five.log 2>&1 </dev/null &`. Keep the private profiler database on the board. End the isolated job to roll back. The wrapper restores the original server with the experiment lock descriptor closed. Verify exit files, maps, telemetry, profile, SSH and health after each stage.

Collect from the Mac with `bash jetson/five12/collect test-five NEW_DIRECTORY`. The offline report runs as `python3 -B jetson/five12/analyze.py NEW_DIRECTORY`. No model answer is executed or included. Only synthetic timings, hashes, scores, exit records and telemetry belong in the results.

## Dispatch · 12 December 2026

From the idle runtime root, the [qualification wrapper](qualify) ran the guarded private link and a separate three-second trace in one session. For a fresh build after a successful probe, copy this wrapper with the other runner files and use `nohup bash five12/qualify fresh-qualification >fresh-qualification.log 2>&1 </dev/null &` with a fresh output name. It expects the original probe folder name. A repeat needs new build paths.

The [candidate](../../results/2026-12-12/lab-12/five12/backend.sha256) dispatched one fused and two down specializations in five-position blocks. The [trace](../../results/2026-12-12/lab-12/five12/operators.tsv) counted 1,071 fused calls and 1,037 down calls, 19.00% and 14.61% of summed kernel durations. It also found 17.40% in mul_mat_q_few. The profiler interrupted the synthetic trace request as planned. It contributes no generation rate or quality score.

## Results · 12 December 2026

[Three alternating pairs](../../results/2026-12-12/lab-12/depth4/summary.json) at fixed depth four reproduced all 18 answers, counts, routes and stops per arm. Both matched all three edit syntax trees and passed two of three JSON checks. Both missed the calendar answer format and the quota function check. The extracted quota code parsed but contained no top-level synchronous function. The groups and bisect controls still hit the token limit. Peak 48.66 °C, minimum available 2,185 MiB.

| Workload | Tokens per arm | Fallback tokens/s | Five-position tokens/s | Fallback wall seconds | Five-position wall seconds |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original long trio | 3,102 | 44.51 | 47.30 | 73.37 | 69.27 |
| Newer long trio | 2,952 | 40.26 | 42.80 | 76.16 | 71.81 |
| Short code | 1,907 | 41.74 | 44.51 | 50.61 | 47.71 |
| Original edits | 540 | 60.58 | 61.03 | 12.36 | 12.27 |

**Decision.** Generation improved 6.28% and 6.31% on the long trios. Wall rates reached 44.78 and 41.11 tokens/s. All six long requests improved at equal depth. The quota failure blocks promotion and the optional confidence trial. Keep T7. At four proposals, accepted fractions were 74.71% and 64.91%.

Changing depth changed 11 of 18 answers relative to the [depth-three shared run](../../results/2026-12-12/lab-12/model/summary.json), including every long response. The higher rate did not compensate for longer answers. Shared depth three completed the original and newer trios in 64.93 and 65.23 seconds. These are separate experiments with different output lengths. Use matched functional grading before considering a different default.

## Round 13 comparison

**Hypothesis.** Combining the [adjacent-row fused kernel](../../dot-experiment/fused13/README.md) with the [large Q4_K projection](../../dot-experiment/verify13/README.md) reduces verification time at the same four proposals. Compare the qualified five-position backend (A) with these two changes together (B). Apply the same thresholds and exact parity rules above. This tests the combined change, so individual contributions cannot be inferred from the generation rate. Keep confidence unchanged. Exit the private process and restore the original boost server after each experiment.

Copy the two linkers beside their qualifying probes. Copy [qualify13](qualify13) alongside the runner files in a new directory named round13. With idle boost and the same preflight as above, run the following stages separately, checking exit files, telemetry, hashes, dispatch, SSH and chat between them. The trace must show both clustered2048 with five positions and stripe2048 with 248,320 rows. These examples require fresh output names.

```sh
nohup bash round13/qualify13 fresh-link >fresh-link.log 2>&1 </dev/null &
# Only after qualification and restoration
nohup bash round13/run fresh-run combined >fresh-run.log 2>&1 </dev/null &
```

Use the same Mac collector with the new run name and a new local folder.

[Dispatch on 12 December](../../results/2026-12-12/lab-13/dispatch/operators.tsv) confirmed 1,080 clustered2048 and 33 stripe2048 calls in the separate trace. The [combined receipt](../../results/2026-12-12/lab-13/dispatch/combined.sha256) identifies the tested library. The trace is deliberately interrupted and excluded from all generation scores.

## Three-kernel comparison

The [IQ1_M probe](../../dot-experiment/iq13/README.md) cleared the higher 15% threshold on both passes and both sizes. Prioritize a matched test of all three improvements together against five12 before spending six sessions timing the first two alone. The `stack` mode keeps depth four, all prompts and sampling fixed. It uses five12/five (A) and iq13/full (B). This name identifies a CUDA build. Thinking stays Off. Apply the same three-pair performance, parity, quality, memory and rollback requirements as the original comparison. The hypothesis is at least 1% better sustained generation and better wall rate on **each** trio, with two or more wins per set. The 50 tokens/s goal is a separate measure.

With the first two kernels qualified, copy the IQ1_M linker beside the probe. Place [qualify_iq](qualify_iq), trace, run, trial.py, compare.py, pairs.py and isolate in a fresh stack13 directory. As before, start only on idle boost, check exits, telemetry, maps, hashes, all three kernels in the dispatch trace and full recovery between stages. End the isolated job to roll back. Use new names for outputs.

```sh
nohup bash stack13/qualify_iq fresh-stack-link >fresh-stack-link.log 2>&1 </dev/null &
# Only after successful verification and restoration
nohup bash stack13/run fresh-stack stack >fresh-stack.log 2>&1 </dev/null &
```

[The stack trace](../../results/2026-12-12/lab-13/stack-dispatch/operators.tsv) confirmed all three operators using the [qualified library](../../results/2026-12-12/lab-13/stack-dispatch/backend.sha256) on 12 December. It recorded 1,102 clustered2048, 280 iq1_gate and 34 stripe2048 calls. No profiler-instrumented request enters the paired trial.

## Paired down projection

Mode `paired` tests whether [reusing the IQ2_XS down weights](../../dot-experiment/down14/README.md) on repeated experts helps actual coding enough to justify the extra grouping launch. Compare iq13/full with down14/full at the same depth four. Keep IQ2_S and all other kernels unchanged. Check the same six sessions and exact answers, the same ≥1% improvement on each long trio, wall time, short code, edits, quality, stops and memory limits above. End the isolated job to restore boost. Do not promote based on speed alone.

Use a fresh directory with the same files as for stack13, named paired14 in this example. Copy the down14 linker beside the successful probe. With idle boost, run each stage separately, verifying chat and SSH recovery between stages. Confirm `pair_routes` and `reuse_down` dispatch together with the three prior operators. Use the same collector and a fresh local destination.

```sh
nohup bash paired14/qualify_iq fresh-pair-link paired >fresh-pair-link.log 2>&1 </dev/null &
# After dispatch verification and restoration
nohup bash paired14/run fresh-pair paired >fresh-pair.log 2>&1 </dev/null &
```

## Three-kernel result · 12 December 2026

[All 18 pairs](../../results/2026-12-12/lab-13/stack/summary.json) matched at fixed depth four, including every answer hash from the prior depth-four trial. The three changes together improved each of the six longer requests. Each trio pooled three requests, one per task per arm. Peak 48.59 °C, minimum available 2,168 MiB.

| Workload | Tokens | Five12 tokens/s | Three kernels tokens/s | Five12 wall seconds | Three kernels wall seconds |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original long trio | 3,102 | 47.31 | 48.83 | 69.23 | 67.24 |
| Newer long trio | 2,952 | 42.83 | 44.18 | 71.73 | 69.64 |
| Short code | 1,907 | 44.39 | 45.80 | 47.79 | 46.51 |
| Original edits | 540 | 60.68 | 61.23 | 12.32 | 12.27 |

Wall rates on the longer tasks rose to 46.14 and 42.39 tokens/s. Only stock reached 50 individually at 50.74. Both arms matched the three edit trees but again missed the quota function and calendar JSON checks. The two short cutoffs persisted. Both pooled rates missed 50. Keep T7.

## Combined expert reuse

Mode `reuse` compares the three-kernel stack (A) with that same stack plus the paired IQ2_XS down projection and [IQ2_XXS fused projection](../../dot-experiment/group15/README.md) together (B). Both components must pass their own kernel and dispatch checks. The aim is to test the full configuration on coding tasks. Do not attribute a combined throughput gain to either individual component. Prioritize this test over a separate down-only timing run if both qualify.

Require the same ≥1% pooled gain, wall improvement, two wins per trio, exact parity and all other screening criteria above. Report both trios against 50 separately. Preserve all failed checks. Restore boost even after an improvement. No change to sampling or depth is part of this trial.

Use the same files as for paired14 in a fresh grouped15 directory. Copy the group15 linker beside the successful graph probe. From idle boost run the two stages separately, checking SSH, health, all hashes, exit records and telemetry each time. Require plan14, grouped15, pair_routes, reuse_down, iq1_gate and stripe2048 in the trace. Collect the final run as above.

```sh
nohup bash grouped15/qualify_iq fresh-group-link reuse >fresh-group-link.log 2>&1 </dev/null &
# After dispatch verification and restoration
nohup bash grouped15/run fresh-group reuse >fresh-group.log 2>&1 </dev/null &
```

### Checking the profiler

The [first trace](../../results/2026-12-12/lab-15/dispatch/operators.tsv) and [repeat](../../results/2026-12-12/lab-15/recheck/operators.tsv) show all six expected kernels. Each contains 37 fewer reuse_down records than pair_routes records. In both traces each discrepancy occurs after the same planner node, followed by the weighted reduction. Grid and graph node indices both advance by two across a 300–338 µs interval, and CUDA records creation of the intervening node. These observations are consistent with a profiler omission. They do not prove what executed during the gap. Leave the counts as recorded. Avoid inferring exact kernel shares or speed from these traces.

Use `python3 -B dispatch.py PATH_TO_CUDA_SQLITE` with [the read-only inspector](dispatch.py) to reproduce the [first](../../results/2026-12-12/lab-15/dispatch/records.json) and [second](../../results/2026-12-12/lab-15/recheck/records.json) checks. It inspects adjacent kernel events within each stream, including intervening events of other kinds of kernels. No output text or trace database belongs in the results. The separate unprofiled trials verify answer, token, route and timing effects.

## Reuse result · 12 December 2026

**The original long trio cleared 50 sustained generation tokens/s. The newer trio did not.** [Six sessions](../../results/2026-12-12/lab-15/reuse/summary.json) compared the three-kernel control with both weight-reuse changes together. The profiler and diagnostic counters were absent. All six long tasks improved. The reductions in total wait were 2.96 and 3.24 seconds for the two sets.

| Workload | Tokens per arm | Control tokens/s | Reuse tokens/s | Control wall s | Reuse wall s | Reuse wall tokens/s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Original long trio | 3,102 | 48.91 | **51.32** | 67.12 | 64.15 | 48.35 |
| Newer long trio | 2,952 | 44.22 | **46.48** | 69.59 | 66.35 | 44.49 |
| Six short requests | 1,907 | 45.84 | 48.15 | 46.47 | 44.46 | 42.90 |
| Original edits | 540 | 60.97 | 61.72 | 12.27 | 12.16 | 44.42 |

The original and newer trios gained 4.91% and 5.12% at fixed depth. The candidate's individual generation rates were 53.34, 52.54 and 49.04 for stock, tiles and sphere, then 49.22, 47.15 and 44.08 for calendar, runsort and quota. Each task ran once per arm. These tasks have now been reused for tuning. They cannot establish expected performance on an unseen repository.

**Decision — keep live T7.** All 18 pairs matched, including all three edit trees. Two of three expression checks passed. The calendar expression returned malformed JSON and the quota response lacked a top-level synchronous function. The short groups and bisect replies still hit their caps. The speed checks passed but the overall screen failed. No generated answers were run. Peak 48.53 °C, minimum available 2,158 MiB.

The [earlier T7 arm](../../results/2026-12-12/lab-12/model/summary.json) completed these sets in 66.05 and 66.42 seconds, with 2,808 and 2,653 generated tokens. Four proposals changed all six long answers and increased total output. The near-identical wall time on the newer set illustrates why performance should be measured through a correct completion. These separate runs cannot establish a causal speedup over live T7.
