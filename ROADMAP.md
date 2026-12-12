# Qwen4 improvement roadmap

Updated 13 December 2026 · Orin NX 16 GB · single user · through round 20

**Next priority — correct fixes per hour on fresh tasks.** Count failed attempts and verification time. Track first-pass solves separately. [Quality plan and research](quality/IMPROVING.md).

**Throughput reference — 50 sustained coding tokens/s on fresh work.** [32K boost](jetson/profile.boost) now uses Q8 DFlash2 depth four and expert reuse at the same MAXN setting. In [matched testing](results/2026-12-12/lab-16/confirmation/compare/summary.json), it delivered **51.37 tokens/s** on the original trio and **47.83** on the newer trio. The six tasks combined reached **49.71**, or **46.91** with overhead. Both trios are development workloads. [Live checks](results/2026-12-12/lab-16/live/live.jsonl) verified the promoted path. [T7](jetson/profile.t7) remains available for rollback and [wide](jetson/profile.wide) stays on T7.

[Next tests](#next-tests) · [Completed work](#completed-work) · [Further experiments](#further-experiments) · [Discussion required](#discussion-required) · [Results](RESULTS.md)

## How much of the original plan shipped?

| Original proposal | Where we are |
| --- | --- |
| 1. Establish IQ1_S on MAXN | Done for text at 4K. The [external 8K photo test](HARDWARE.md) used Super and vision. We have no comparable local photo result. |
| 2. Compare IQ1_M and IQ2_XXS | Both fit. IQ1_M won the early balance of speed, RAM and short checks. A broader head-to-head coding quality trial remains open. |
| 3. Investigate Super | [Read-only checks](POWER.md) confirmed MAXN at 918 MHz. Super needs a different flash. No local Super speed measurement. |
| 4. Add multi-token prediction and custom CUDA | Shipped. Native MTP was tested. [Boost](jetson/qwen4) uses a separate Q8 DFlash2 drafter, four proposals, a full target verifier and custom SM87 libraries. |
| 5. Test the 5.3 GB split and predictive caching | Open. [Mapped IQ4_NL embeddings](jetson/serve) use NVMe on demand. Experts and active conversation cache stay in shared RAM. No expert streaming, predictive cache or SSD KV tier deployed. |
| 6. Build a dedicated engine | Partly addressed through private extensions to [pinned llama.cpp](snapshots/2026-12-12-boost/upstream). Linux, CUDA and SSH remain. No engine rewrite or bare-metal port. |

## Next tests

A checked box records completed work, including rejected trials. **Keep**, **candidate**, **reject** and **defer** describe the decision. Check a box after recording the date, comparison, outcome, decision and evidence. Add a new box for any follow-up. Preserve the earlier measurement.

- [x] **12 December · Give two examples with the broken expression · reject.** [12 new Python bugs](results/2026-12-12/lab-18/development/summary.json) gave 10 solves in both arms and after a conditional retry. The restricted worker rejected a valid builtin. List available tools for both prompts and remove the broken expression on retry.
- [x] **12 December · Rewrite on a public failure · reject.** [16 short tasks](results/2026-12-12/lab-18/confirmation/summary.json) gained a format solve. [24 multi-rule tasks](results/2026-12-12/lab-18/complexity/summary.json) gained four logic fixes and a cutoff. [Combined](results/2026-12-12/lab-18/rewrite.json) 20/40 → 25/40. Test a newline stop on the second request.
- [x] **12 December · Stop the rewrite after one line · candidate.** [17 fresh retry calls](results/2026-12-12/lab-18/line/summary.json) kept all five gains without extra cutoffs. Including grading, 93.93 → 135.43 s. Four public passes still failed hidden cases. Verify the same policy on 24 independent tasks.
- [x] **12 December · Replicate on independent Python bugs · keep as opt-in.** [24 fresh functions](results/2026-12-12/lab-18/replication/summary.json) gave 10 → 14 solves, three logic fixes and one cutoff recovery. No additional cutoffs. All 14 passed [extra checks](results/2026-12-12/lab-18/replication/extra.json). Time with grading 62.17 → 93.22 s, so fewer solves per hour. Use the [prompt helper](quality/repair18/README.md#try-the-two-prompts) only for this narrow task.
- [x] **12 December · Full-function escalation · keep optional.** [Development](results/2026-12-12/lab-19/logic/summary.json) 8 → 11 and [independent](results/2026-12-12/lab-19/logic_check/summary.json) 5 → 11 of 16 after the prior one-line method. All gains passed extra checks. Costs rose 79 → 117 and 74 → 119 s. Try full functions as the first request on new tasks.
- [x] **12 December · Target failing modules · mixed.** [Development](results/2026-12-12/lab-19/projects/summary.json) 6 → 8 and [replication](results/2026-12-12/lab-19/projects_check/summary.json) 5 → 8 of 12. Repeating unchanged requests gained nothing. Gains were sensitive to formatting, an unsupported method and extra whitespace checks. [Harder projects](results/2026-12-12/lab-19/projects_hard/summary.json) stayed at 8/12, [reduced GA1A tasks](results/2026-12-12/lab-19/projects_history/layout.json) at 1/3 allowing both layouts. Defer automatic use. Test specific feedback.
- [x] **12 December · Feed back the failed function and public checks · candidate.** [36 earlier projects](results/2026-12-12/lab-19/feedback_dev/summary.json) improved 23 → 25 in 187 → 244 s. Test this on unseen projects.
- [x] **12 December · Measure real search overhead.** [Three local checkouts](results/2026-12-12/lab-19/search.json) gave median repeated searches of 41 and 47 ms at two budgets. Keep search separate from correctness. Investigate additional targeted tests when hidden failures dominate.
- [x] **12 December · Check Off feedback on 16 unseen projects · reject.** [10 → 11](results/2026-12-12/lab-19/feedback/summary.json) recovered the save queue but missed the two-project requirement. Reuse the exact five eligible retry prompts with Short.
- [x] **12 December · Use Short on failed functions only · candidate.** [10 → 12](results/2026-12-12/lab-19/short_dev/summary.json) fixed fault counting and passenger distribution, losing the Off correction to the save queue. Time increased from 84 to 186 s. Compare against a fresh first pass before recommending.
- [x] **12 December · Replicate Short corrections · keep optional.** [16 independent projects](results/2026-12-12/lab-19/reasoning/summary.json) improved 4 → 11, no lost solves, all 33 extra checks passed. Measured time 91 → 331 s, 34 s per extra project, 25% lower throughput. Keep manual selection.
- [x] **13 December · Select Short from reported failures · keep optional.** [Project Chat](chat/README.md#thinking) uses Off first and Short on recognized failure reports. Unit and browser checks cover the budget and override behavior. No automatic execution. Compare actual user reports on new tasks before claiming a quality gain.
- [x] **13 December · Recheck speculative decoding · keep routing.** [Two earlier edits](BENCHMARKS.md#coding-round-2--2026-12-12) took 22% less time with prompt lookup. Always-on lookup slowed new code. All [16 initial](results/2026-12-12/lab-19/reasoning/first.jsonl) and [12 Short](results/2026-12-12/lab-19/reasoning/next.jsonl) requests used the edit route. Accepted lookup spans were not recorded.
- [ ] **Measure lookup on Short corrections.** At boost depth four, alternate at least three matched pairs with the [route override](CODING_RUNBOOK.md#automatic-routing) on fresh high- and low-overlap edits. Measure accepted spans, wall time, correct fixes, regressions, cutoffs and memory. Keep reasoning budgets fixed.
- [x] **13 December · Recheck published layer looping · uncertain.** [Paired analysis](quality/loop20/paired.md) found 13 gains and seven losses on 175 coding problems. Shorter reasoning on HumanEvalFix motivates a separate test with thinking enabled.
- [x] **13 December · Loop layers 12–27 · reject for direct coding.** First launch stopped on an incorrect layer-count check. The [complete rerun](quality/loop20/README.md) solved 8/12, 7/12 and 7/12 for one, two and three passes in 128, 170 and 221 seconds. Retain boost.
- [ ] **Check reasoning compression separately.** If testing recurrent depth again, use fresh failed functions with identical Short budgets. Count all tokens, loss of drafting, reload time, regressions and verified fixes. Require retention of one-pass solves and higher solves per hour before replication.
- [ ] **Reduce the cost of a correction.** Compare Off, 256 and 512 reasoning tokens on identical visible failures in new projects. Track developer review time separately. Retain all Short solves, avoid extra cutoffs and reduce time per additional complete project.
- [ ] **Compare a full function as the first answer.** Use unseen, equally complex problems and match the same tool list in both prompt and worker. Compare correctness and total time against conditional escalation, including cutoffs and cases where examples miss a bug.
- [ ] **Check repair quality on unseen bugs.** Freeze new projects, visible examples and independent tests before generation. Compare the model with uniform selection among test-passing patches and with unconstrained first attempts. Rotate option order. Report stable solves, false agreements, failed checks and elapsed time. Keep the 18 reserved edits untouched.
- [ ] **Validate cold coding throughput on unseen tasks.** Freeze new coding requests before tuning, including low draft acceptance and repeated identifiers. Run matched T7 and reuse builds at their respective depths with cache disabled. Compare at least three alternating pairs, separate model load, prompt work and first text, and require 50 sustained generation tokens/s plus equal or better time to correct solutions. Repeat on independent tasks before claiming 50 on fresh work.
- [ ] **Reduce the two short cutoffs.** Keep the existing limits as controls. Try the next larger limit separately. Score completed functions, assertions, time to a correct answer and memory. Do not count extra tokens alone as a gain.
- [ ] **Locate the wait on fresh 20K and 28K inputs.** Split tokenization, mapped table reads, page faults and GPU prompt work. Separate first load, warm model with new input, changed suffix and continuation. Aim for ≥10% lower time to first correct answer at both sizes, passing all [four controls](ROUND7.md). Test prefetching only needed rows if I/O dominates. Otherwise profile the busiest prompt kernel.
- [ ] **Resolve offer ranking.** Review valid alternatives for [py_offer](quality/edits_more/README.md), freeze a new development grader and rerun both orders. Preserve prior scores. Require all pairs scored, every High match retained and ≥20% less total wait each pass without new format errors or cutoffs.
- [ ] **Improve conceptual search.** Freeze fresh file and line labels locally. Reserve one excerpt for a caller or definition only when exact hits leave room. Beat both top-four and required-line coverage at 10,000 bytes with no exact-match losses. Time cold and warm search and grade synthetic answers.

## How to decide

Follow [preflight, isolation and restoration](AGENTS.md#run-jetson-experiments-safely) and [privacy rules](PRIVACY.md). Declare the hypothesis, control, success threshold and rollback before running. Freeze tasks, sampling, output limits and cache state. Follow the [round procedure](ROUND7.md). Use one guarded workload at a time. Stop at ≥75 °C or below 1,200 MiB available. The live guard covers only its client. Restore the saved profile and serving state and check SSH and health.

Alternate at least three matched pairs for performance claims. Pool tokens over summed generation seconds. Report wall time, first final text, acceptance, stops, edit correctness, solved tasks, format failures, peak temperature and minimum RAM. Check dispatch and bit parity before inference for transparent kernels. Never execute timing answers. Use [reviewed synthetic grading](quality/README.md) separately. Keep private workloads local and report aggregates only.

## Completed work

All entries below are from 12 December 2026. Early medians, standalone kernel timings and pooled long generation use different workloads. Compare numbers within each experiment. [Journal](JOURNAL.md) has settings, build failures and retries.

### Promotion and correctness

- [x] **Reject the first reminder.** [Comparison](results/2026-12-12/lab-16/compare/summary.json) improved both trios and fixed the original quota and calendar answers. Both builds passed 32 independent function inputs. An object wrapper lost a previous JSON solve. Six of [12 reminder variants](results/2026-12-12/lab-16/json/score.txt) passed 5/6. None solved the negative-value filter.
- [x] **Promote depth four with expert reuse and revised guidance.** [Paired repeat](results/2026-12-12/lab-16/confirmation/compare/summary.json) improved pooled long generation by 14.6%. Three edits matched and both builds passed all 32 independent inputs. See [quality details](jetson/round16/README.md). The two earlier short cutoffs remain.

### Model, drafting and routing

- [x] **Keep IQ1_M.** [4K plain sweep](results/2026-12-12/summary.tsv) in IQ1_S / IQ1_M / IQ2_XXS order gave 16.43 / 15.85 / 14.93 mixed prose and code tokens/s, 10,212 / 11,200 / 12,160 MB peak system RAM and 4 / 6 / 4 of six short checks. All code replies hit the cap. [Four-prompt shortlist retest](results/2026-12-12/coding-02/summary.tsv) gave 32.31 / 33.02 / 31.68. All missed a JSON contract.
- [x] **Keep Q8 mixed input, initially depth three.** [Native MTP](results/2026-12-12/summary.tsv) at depths 1–3 reached 25.71 / 26.82 / 26.17 mixed tokens/s. Stock Q4 DFlash2 at 4/6 reached 21.22 / 19.74. Mixed inputs lifted depth-four code from 23.50 to 34.43. Mixed Q8 at three reached 27.84 overall vs Q4 at 27.54. Q4 later lost on prose and wall rate. Native MTP two remains a fallback.
- [x] **Keep sparse penalties and draft shortlist.** [Four-code median](results/2026-12-12/coding-02/summary.tsv) rose 31.14 → 32.40 → 33.02. Limiting draft projection to 65,536 IDs reduced acceptance from 74.4% to 72.0% while saving time. Target vocabulary stays intact.
- [x] **Reject early deeper defaults.** [Four and five proposals with cutoff on five](results/2026-12-12/coding-02/summary.tsv) slowed code. [T6 depth four](results/2026-12-12/lab-06/summary.tsv) improved short speed but matched only 3/8 replies. [Adaptive three/four](results/2026-12-12/lab-07/summary.tsv) fell from 44.51 to 43.31 on isolated short code and changed two answers.
- [x] **Keep automatic edit lookup.** [Eight-token matches](BENCHMARKS.md) with up to 24 then 48 proposals cut two edits from 18.77 to 15.07 then 14.70 s. Always-on lookup slowed new code, even with stricter matching. [Routing](results/2026-12-12/auto-03/comparison.tsv) preserved 8/8 fixed outputs, with seven further turn checks. This routes edits independently of thinking mode.
- [x] **Reject unsafe attention shortcut and forced brevity.** [Round two](JOURNAL.md#2026-12-12--coding-round-2) recorded an illegal CUDA access when skipping block ranking. No speed score. Concise prompts cut 43.12 to 24.09 s but produced incorrect edge cases.
- [x] **Reject copying the target presence penalty to draft scores.** [Shadow comparison](jetson/shadow13/README.md) identified 28 recoverable choices at the risk of losing 63 accepted tokens on the original tasks, and 46 at the risk of losing 69 on the newer tasks. Both trios failed the screen. No model choices were changed.
- [x] **Reject expected-prefix scoring.** [Read-only DFlash2 trial](jetson/prefix15/README.md) found net opportunities of one and zero positions across the two trios. Including CPU scoring, both estimates missed 1%. Keep greedy selection.

### CUDA and host work

- [x] **Reject extra graph and thread settings.** [Graph optimization, requested backend sampling, whole graphs and two threads](results/2026-12-12/summary.tsv) failed to beat their respective controls. [T7 trace](jetson/round11/README.md) put direct inter-launch gaps at 0.10% and probable target verification at 84.44% of one sample. Keep 512-node chunks.
- [x] **Keep compact greedy sampling.** [8K comparison](results/2026-12-12/tune-04/summary.tsv) improved short code 34.98 → 35.75. Conditional sampler copies reached only 35.06. [Full fallback](jetson/tune/SAMPLER.md) cost 1.97% in sampled CPU time. Defer budgeted compact sampling unless it clears the 5% screen.
- [x] **Keep selective IQ2 kernels.** [IQ1_M](results/2026-12-12/coding-02/summary.tsv) gave 32.98 vs 33.02. [Broad IQ2](results/2026-12-12/tune-04/summary.tsv) slipped to 34.71 vs 34.98. T2 down reached 37.52, T2 plus compact 38.41, T3 plus compact 39.08 and fused T4 plus compact 40.80 live. All reproduced the earlier answers.
- [x] **Keep T5 and selected T6 paths.** [Q4_K staging](results/2026-12-12/context-05/summary.tsv) improved isolated 32K short code 41.12 → 41.88. [T6](dot-experiment/round6/README.md) cut two down projection times 27.45% and 15.49%. Dropped the IQ2_S change after a 4.13% slowdown.
- [x] **Keep T7.** [Packed selectors](dot-experiment/round7/README.md) saved 9.4–13.9% on three kernels with 958,464 outputs matching. Retained T6 for IQ2_XXS down. [Live sustained](results/2026-12-12/lab-07/summary.tsv) rose 43.69 → 45.03, edits slipped 60.28 → 59.63. All 11 replies matched, including two short cutoffs and a stock validation bug.
- [x] **Reject separate Q4_K scratch space.** [Barrier removal](jetson/round8/README.md) matched every float but saved at most 0.212%, below 1%.
- [x] **Candidate only.** [Shared selectors](dot-experiment/round11/README.md) cut fused time 4.83–7.65%. [Replay](dot-experiment/replay/README.md) slowed with adjacent columns but saved 7.43–9.41% with five-block launch bounds. [Matched isolated runs](jetson/round11/TRIAL.md) gave T7 44.97, shared 45.83, combined 46.04 sustained. All 33 replies matched. One run per long task per arm. Defer replay at only +0.45% over shared.
- [x] **Defer shared selectors for deployment.** [Three alternating pairs](results/2026-12-12/lab-12/model/summary.json) improved original coding 45.06 → 45.81 and fresh coding 41.73 → 42.50. All 18 pairs matched. Both passed three edits and 2/3 JSON questions, but only 2/3 fresh function checks. The speed threshold passed and the overall screen failed.
- [x] **Reject grouped IQ2 down across all sizes.** [Two positions](results/2026-12-12/lab-12/down12/probe.txt) saved about 10% with grouped warps but three and four slowed. Staged tables cost more. Retain T7 until a separately tested shape qualifies.
- [x] **Reject general Q4_K stripe staging.** [Four variants](results/2026-12-12/lab-12/verify12/probe.txt) matched T5. Best large projection saving 4.63%, only 0.45% at 65,536 rows. None met 1% on every shape.
- [x] **Candidate for depth four.** [Five-position kernels](results/2026-12-12/lab-12/five12/probe.txt) matched 368,640 outputs. Fused IQ2_XXS, IQ2_XS down and IQ2_S down saved 19.75%, 12.94% and 8.10% in isolation.
- [x] **Keep depth three.** [Matched depth four](jetson/five12/README.md) with five-position kernels improved original 44.51 → 47.30 and newer 40.26 → 42.80. The 18 pairs matched, including malformed calendar JSON and no top-level synchronous function on quota. Changing depth altered 11/18 replies. Longer answers took more time on both trios. Hold the confidence trial.
- [x] **Defer two-position down grouping.** [Repeated comparisons](dot-experiment/down13/README.md) saved another 3.15% and 1.48% over eight warps at two positions. No qualifying improvement at three or four.
- [x] **Qualify two kernels for a combined test.** At four and five positions [fused adjacent rows](dot-experiment/fused13/README.md) saved 2.49% and 4.94% and [large Q4_K](dot-experiment/verify13/README.md) saved 4.56% and 4.86% in isolation. Retain the old layout on smaller projections.
- [x] **Qualify smaller IQ1_M selectors.** [8 KiB lookup table](dot-experiment/iq13/README.md) saved 30.07% at five positions and 22.86% at four on replay. The generic operation accounted for 7.35% of the earlier trace. Require a separate matched coding result for any overall claim.
- [x] **Measure expert reuse.** [63,880 layer observations](dot-experiment/reuse13/README.md) averaged 23.92 and 23.98 distinct experts per 40 selections. About 40% of selections repeated within a layer. Repeated selections do not imply equivalent memory savings.
- [x] **Reject smaller Q8_0 stages.** [Reduced staging](dot-experiment/q814/README.md) saved 7.12–7.15%, below 10%. The occupancy estimate also differed from the declared check. No deployment.
- [x] **Reject four fused pairing layouts.** [Weighted time](dot-experiment/group14/README.md) fell about 20% for the strongest variant, but all four slowed the all-distinct control.
- [x] **Qualify IQ2_XS pairing only.** [Down projections](dot-experiment/down14/README.md) saved 11.26–13.58% with 24 distinct experts and 1.69–1.74% with 40 on XS. IQ2_S regressed on the latter. Keep S unchanged.
- [x] **Keep three kernels off the live profile.** [Matched depth four](results/2026-12-12/lab-13/stack/summary.json) improved 47.31 → 48.83 on the original trio and 42.83 → 44.18 on the newer trio. All 18 pairs matched. Only inventory reached 50 individually. The quota and calendar failures persisted.
- [x] **Qualify aligned fused pairing.** [Nine layouts with graph replay](dot-experiment/group15/README.md) produced three eligible variants. Mode 5 saved 23.56% and 23.59% weighted time, including the planner, with ≥5.49% savings on all-distinct input. Selected mode 5 for the combined trial.
- [x] **Hold expert reuse in round 15.** [Three matched pairs](results/2026-12-12/lab-15/reuse/summary.json) with both changes improved original 48.91 → 51.32 and newer 44.22 → 46.48. All six long tasks sped up. All 18 replies matched, including the quota and JSON failures. The newer trio needs a further 4.47 seconds cut from 63.51 generation seconds at fixed length to reach 50.
- [x] **Check the profiler discrepancy.** [Two incomplete traces](jetson/five12/README.md#checking-the-profiler) each contained 37 fewer down consumer records than planner records. [Direct entry counters](dot-experiment/count15/README.md) on a separate full request matched 4,752 down and 6,336 fused calls per planner and consumer over 198 rounds.

### Context, memory and clients

- [x] **Keep mapped embeddings and resident KV.** [8K allocations](QUALITY_AND_SSD.md) showed 160 MiB main KV, 40 MiB index and 11.25 MiB draft cache. Same-prefix reuse cut one answer from 8.05 to 1.09 s. No SSD KV implementation tested.
- [x] **Keep 32K, batch 1,024 and r6 checkpoints.** [Batch alone](results/2026-12-12/lab-06/b1024/long.jsonl) improved the 28K first answer but slowed suffix changes. [T6 with r6](results/2026-12-12/lab-06/t6/long.jsonl) brought first answer 103.75 → 87.46 s, continuation 1.08 s, changed question 1.32 s and edit 2.59 s. Multiple changes contributed.
- [x] **Keep 48K optional.** [40K and 48K](ROUND7.md) passed 4/4 each at batch 512. 44,006 source tokens took 165.15 s fresh and 1.10 s on continuation, minimum 1,793 MiB available.
- [x] **Keep focused retrieval.** [Local sizing](project_context/README.md) estimated 105/108 matched pairs fit 32K. [Index search](results/2026-12-12/lab-06/search.jsonl) returned a correct synthetic answer from three files in 1.94 s vs 87.46 s for full source. Distinctive names helped. [Declaration tie-break](index/README.md) improved inclusion 0/3 → 3/3 at fixed budget.
- [x] **Keep keywords first.** [Mixed expansion](index/README.md) improved tuning hits 2 → 16 of 23 but [fresh hits](chat/UNSEEN.md) fell 4 → 3 of 12. Keep mixed optional and reuse cached vocabulary only when valid.
- [x] **Keep explicit project notes.** [Scoped fixes](memory/RECALL.md) improved expected recall 13/14 → 14/14 and removed 11 irrelevant recalls. A [stock rule retry](results/2026-12-12/lab-06/stock-note.jsonl) corrected the field on inspection. One changed prompt cannot establish a general gain.
- [x] **Keep the existing API for Cline.** On 12 December, [Cline CLI 2.14.0](chat/CLINE.md#what-has-been-tested) used two streamed Chat Completions through the real HTTPS gateway with a scripted model. It read the disposable file and returned the marker. A first CLI configuration attempt failed authentication. An unrelated config query timed out. Use the [tested temporary home](chat/check_cline.py) and set the real context size in the editor. Next verify tool selection on live synthetic work.
- [x] **Keep stage timings and optional gateway.** [Project Chat](chat/README.md) exposes preview, capacity and timing. [LAN](chat/LAN.md) passed mock loopback streaming and access tests. No live editor throughput claim.

### Correctness and reasoning cost

- [x] **Defer constrained fragment answers.** [Order check](results/2026-12-12/lab-17/fragments/summary.json) scored 4, 8 and 6 out of 12 with four shared solves. The minimum missed six. All replies were valid. One unanimous patch was wrong. Use new tasks and stronger behavior checks.

- [x] **Reject grammar for accuracy on new arrays.** [Fresh replication](results/2026-12-12/lab-17/replication/summary.json) retained exactly 5/16, with two invalid responses replaced by wrong values. Keep independent value checks.
- [x] **Qualify one test-informed retry for further study.** [12 existing repairs](quality/feedback17/README.md) improved 0 → 4 solves with 11 corrections, 39 → 21 missed checks. Each correction included one public check and restricted choices. Measure direct selection separately.
- [x] **Check the test up front.** [Direct](results/2026-12-12/lab-17/direct/summary.json) retained four and added two solves on the same tasks. Probe order effects before trusting this result.
- [x] **Reject letter-based patch selection.** [Cyclic order](results/2026-12-12/lab-17/rotate/summary.json) reduced six solves to one and four. No shared solve across all three. Test exact fragments instead.

- [x] **Defer zero penalty on arrays.** [24 development pairs](results/2026-12-12/lab-17/zero/summary.json) improved 4 → 7 solves. Two numerical misses became solves. Five format failures remained. Grammar also solved seven, faster overall. Replicate grammar only on fresh examples.

- [x] **Qualify integer-array grammar for replication selection.** [24 development pairs](results/2026-12-12/lab-17/grammar/summary.json) improved from 4 to 7 exact with all four prior solves retained. All three gains recovered invalid replies. Compare zero penalty separately before selection.

- [x] **Reject native Low on strict arrays.** [24 matched pairs](results/2026-12-12/lab-17/arrays/summary.json) gave 4/24 Off and 1/24 Low, with 6 and 22 format failures. No cutoff. Keep the current defaults. Test a format constraint independently with Off.

- [x] **Keep manual Off, Short and Full.** [Python](quality/README.md) went from 0/3 to 3/3 with thinking, mean wait 16.2 → 57.2 s. [Repair solves](quality/repairs/README.md) were 0/3/6 out of 12 respectively, with 10/4/3 format failures. Auto saved about 30% but lost two Full solves. [Retry replay](#what-to-skip-for-now) would solve 5/12 and cost more than Full.
- [x] **Keep Low opt-in and penalty 1.5.** [Native Low](quality/effort/README.md) cut three line edits 16.34 → 6.63 s but lost one patch format and slowed patch choices. Zero penalty helped patches and slowed edits. Immediate grammar gave Full no final text. [Longer edits](quality/edits_more/README.md) saved about 27% total with Low, higher median and only 5/6 reviewed matches each.

## Further experiments

### Reversible profiling and implementation

- [ ] **Measure draft acceptance by position.** Split new code, low-overlap edits, prose and multilingual cases. Measure verified tokens per step and draft cost. Compare full projection with shortlist, then native MTP one on prose. Only revisit depth or confidence with a new hypothesis and separate quality checks.
- [ ] **Reduce GPU verification time.** Profile remaining generic paths by tensor type before writing another specialization. Check repeated and skipped routes, padded strides and bitwise parity. Measure register pressure and each shape before a full model test. Separately check for repeated activation conversions.
- [ ] **Time host preparation.** Instrument draft assembly, selector readback and target setup around the [two 32 KiB uploads](jetson/round11/README.md) on coding and thinking. Gaps totaled 3.12% in one trace. Only change transfers or synchronization if they cause measurable stalls.
- [ ] **Benchmark edit lookup.** If supported by the pinned router, compare ngram-mod with ngram-simple at fixed depth three. Require faster wall time on high and low overlap edits with equivalent output and no new-code regression.
- [ ] **Measure chat overhead.** Compare exact token counting with local estimates and exact boundary checks. Require identical fit decisions on Unicode, multi-turn, near-limit and profile changes. Keep exact counting if any underestimate can escape.
- [ ] **Measure eight-turn reuse.** Count rebuilt draft-window tokens and prefix loss after edits before adding checkpoints. Compare fresh, cached and interleaved conversations. Repeat 48K memory checks.
- [ ] **Broaden recall tests.** Compare scoped and unscoped fixes on symptom-only questions. Score missed and irrelevant notes. Preserve Preview, explicit Save and checkout isolation.
- [ ] **Test final-only formatting.** Check transition out of reasoning on synthetic inputs before applying constraints. Grade invalid format, wrong code and truncation separately. Test larger output caps on fresh versions of the two cutoffs.
- [ ] **Recheck reasoning tradeoffs.** After development screens, compare a 1,024 cap separately from Low. Test [sampling presets](UPSTREAM.md) against greedy with fixed seeds. Positive temperature bypasses compact sampling. Measure repeated identifiers, acceptance, solved tasks and total wait before reconsidering zero penalty. Any new Auto rule must retain every Full solve and save ≥20% in each fresh pass including retries.
- [ ] **Reserve the [18 frozen edits](quality/edits/README.md).** Use only for a predeclared independent comparison after both development screens pass. Score format, changed lines and reviewed behavior separately. Preserve the Python regressions.
- [ ] **Test realistic sessions.** Use disposable synthetic projects for launcher switching, editor streaming, tool round trips, cancellation, idle wake and single-slot queues. Separate client latency from server generation. Keep LAN opt-in.

## Larger engineering bets

- [ ] **Recheck model quality.** Compare IQ1_M with IQ2_XXS on fresh reviewed coding tasks at equal settings that fit. Include load, swap, RAM, power, accepted drafts and correct completions per minute. Screen larger resident quants for memory first. Abliteration has no identified speed benefit.
- [ ] **Test lower-precision KV only if capacity limits useful work.** Compare [Q8_0 with FP16](jetson/round7/CAPACITY.md) including index keys, retrieval, edit correctness and headroom before trying a window beyond 48K.
- [ ] **Qualify upstream releases individually.** Check [migration requirements](portability/README.md), template, tokenizer, PLE, draft features, shortlist, cache and SM87 dispatch. Verify a clean second-board rebuild, rollback, redistribution rights and a license before distribution.
- [ ] **Evaluate storage feasibility offline.** Estimate hot expert coverage, bytes missed per token and read latency from synthetic traces. At 50 tokens/s the entire token budget is 20 ms. Compare fixed residency, recency caching and predictive prefetch against that budget before building a streaming path.
- [ ] **Budgeted compact sampling only if profiling warrants it.** Keep the [5% screen](jetson/tune/SAMPLER.md). Require token parity through natural stops, forced endings, partial UTF-8, draft rollback and ties. Keep full sampling for forced endings, grammars and unsupported states. Never store reasoning.

## What to skip for now

- **Retrying every malformed answer.** Replaying [pass one](results/2026-12-12/lab-08/first.jsonl) and the [repeat](results/2026-12-12/lab-08/repeat.jsonl) with Off first and Full only after an invalid patch would solve 5/12 in 319.57 and 316.26 seconds. Full alone solved 6/12 in 316.95 and 313.98 seconds. These estimates add recorded request times and assume no cache benefit. A well-formed wrong answer never triggers a retry.
- **Repeating rejected experiments unchanged.** [Adaptive drafting](jetson/round7/README.md) slowed coding and changed answers. [Separate Q4_K scratch space](jetson/round8/README.md) saved at most 0.212%. Keep both out of production.

## Discussion required

**Hold all items below until discussed and explicitly approved.** A checkbox is planning only. Keep remote access and the working installation intact. [Hardware research](HARDWARE.md), [power and recovery](POWER.md) and [bare-metal review](BARE_METAL.md) document the constraints.

- [ ] **Model or engine replacement.** If resident models fail important cases, discuss an isolated LookAtMyQuant 5.3 GB trial before the 3.5 GB split. Start with stock routing, measure misses, latency and quality, then vary hot cache size. Treat cache-biased routing, REAP50 and Tarkh Mobile pruning as separate accuracy risks. InferSSD and Colibri are research leads without local proof.
- [ ] **Dedicated ARM64 engine.** Consider an orinfer-style Linux prototype only after isolating a bottleneck the existing libraries cannot address. Require a 16 GB fit, full correctness checks and reversible fallback. AGX and RTX numbers cannot predict NX speed.
- [ ] **System services or storage changes.** The display manager was already inactive. No evidence justifies stripping services. MFlashKV concerns attention history and its reviewed hardware differs. Never give it the mounted system NVMe controller. Any SSD KV research needs a separate device and measured capacity need.
- [ ] **Super maintenance.** Verify physical carrier, supply, 40 W cooling, off-device NVMe and QSPI backups, independent USB recovery, console and tested restore first. The [runtime snapshot](snapshots/2026-12-12-boost/README.md) alone cannot recover firmware. Only during approved on-site downtime consider a supported flash. Recheck SSH and compare 40 W then MAXN_SUPER with MAXN for sustained speed, quality, power, throttling and heat. A 1,173 MHz ceiling promises no specific gain.

### Lightning mode · to test later

- [ ] **Lightning control.** Only after supervised reboot-free round trips under load. Verify one-request browser and terminal on/off, immediate cancellation, exclusive slot, independent watchdog, thermal cutoff and automatic restoration on completion, disconnect, timeout, crash or power loss. Stop on failed restore. [Design](POWER.md)

### Operating system replacement

- [ ] **Minimal Linux or bare metal last.** The [earlier 93.5% GPU activity](BARE_METAL.md) included prompt work and cannot isolate OS overhead. The cited llm.asm comparison ran under Linux. Require measured OS cost, independent recovery and a separate test system before reconsidering loss of SSH, drivers or boot access.
