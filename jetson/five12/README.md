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
