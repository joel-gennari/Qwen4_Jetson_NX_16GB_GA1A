# ISTA IQ2_S speed and quality project

Started 17 December 2026. ISTA is the recommended coding option on the prepared Jetson Orin NX 16 GB. Keep GA1A IQ1_M boost72 as the signed fallback. Record progress here without changing the main GA1A OS priorities.

**[Try native ISTA 128K in an isolated benchmark](../jetson/ista148/README.md#try-native-128k).** The five-layer configuration passed 23/23 coding regressions and retrieved three codes from 130,027 tokens. A separate 19K workload fell below the memory acceptance floor. Keep 64K Quick for everyday use.

**Question** — Can the same Jetson serve ISTA quickly enough to justify a separate harness, and does that combination solve more real coding problems per hour? First optimise execution while preserving the model's answers. On 17 December the owner requested quality work after the IQ2_S gate comparison, ahead of the original speed target.

## Try ISTA in the terminal

The workstation defaults to [resident ISTA 64K](../ga1a_os/PROJECT.md#model-selection) on the updated Jetson. Use `/model ista32` for the original FP16 profile or `/model ista64` to return. Exit a temporary session to restore 64K. Use `ga1a --qwen4` for the original Qwen4 model and browser.

- **Quick** · `/think quick` is the default for direct replies, with Standard thinking for project work and recognised Python repairs. [Live typing and Moon Duel](../ga1a_os/LIVE.md) use the active model.
- **Standard** · `/think standard` starts with 512 thinking tokens. Use `/repair` on 32K or 64K for a self-contained Python function.
- **Deep** · `/think deep` allows 4,096. We recommend this for difficult [paired edits](../ga1a_os/PROJECT.md#working-across-files-with-ista).
- **Ultra** · `/think ultra` allows 8,192 on 32K or 64K. Its effect on coding accuracy and speed is unknown.

All ISTA sizes share one ISTA chat. See [input limits](../ga1a_os/PROJECT.md#ista-thinking-modes) before choosing a larger budget. With [32K prefix reuse](../jetson/ista133/README.md), the 31,721-token test took 114.90 seconds to read and answer, then 2.38 seconds to pick up a changed ending. The [short repair treatment](../jetson/ista134/README.md) recovered 19/20 from the earlier 15/20 and solved 6/6 fresh cases.

## Current result

**[Resident 64K Q8](../jetson/ista144/README.md).** Use `ga1a ask < prompt.txt` for one question or `ga1a chat` for a conversation. The original 32K FP16 profile is available for short coding repairs.

**[Quick chat and Moon Duel](../results/2026-12-19/lab-140/README.md).** A short format cue improved exact replies on 12 new questions from 6 to 12. A character extraction regression on an earlier question led to a separate, narrowly scoped literal check. The pilot returned 12 valid moves on fresh states and matched 11 cues.

**[Thinking budgets at 32K](../jetson/ista138/README.md).** On nine previously used eight-file Python projects, ISTA solved 4/9 at 512, 7/9 at 2,048 and 8/9 at 4,096. Qwen4 solved 2/9, 4/9 and 4/9 respectively. At 4,096, ISTA solved two of the hardest three and Qwen4 had no verified hard solves. ISTA generated 32.33 tokens/s against Qwen4’s 37.72 but took 86.63 seconds per project against 111.88. Each model used its own harness. A supervised ISTA replay starting at 2,048 solved all nine with two extra requests. These small replays informed the recommendation for Deep.

**[Independent verification at 32K](../jetson/ista137/README.md).** Giving ISTA a specific failed check fixed both missed projects on a six-project replay. A generic retry fixed neither. The harder confirmation stayed at 0/3. Checking one module’s output directly later exposed an ordering error that every caller check missed. In the [workstation](../ga1a_os/PROJECT.md#correct-a-failed-pair), use `f` during review or `/pair-fix` after saving to give one concrete failure. Check the revised pair independently before relying on it.

**[Larger projects at 32K](../jetson/ista136/README.md).** The dedicated ISTA harness solved 5/6 after tuning and 1/2 on fresh projects. The first request averaged 37 seconds per project across the six replays. The model selector automatically picks the ISTA harness for either size. Use an explicit `/pair` or accept the one-turn offer when naming both targets. Review both changes and check the caller before relying on a repair.

**[Two-file repairs at 32K](../jetson/ista135/README.md).** The standard project prompt solved 1/6 on ISTA and 5/6 on IQ1_M. Using the short-repair settings on separate ISTA edits solved 3/6. With all three files present, one coordinated request for both exact edits and an explicit statement that the inputs were complete gave 6/6 on the same projects and 4/4 on new ones. The lab applies only reviewed changes on disposable projects. The [ISTA workstation harness](../ga1a_os/PROJECT.md#working-across-files-with-ista) now supports reviewed pairs. Qwen4 retains its original single-edit harness.

**45.94 tokens/s on six long coding requests.** The [four-row CUDA kernel](../jetson/ista129/README.md) and [separate draft scheduler](../jetson/ista130/README.md) each won three paired blocks. The latest build delivered 43.72 tokens/s with request overhead. Its six specialist 512 repairs reached 40.74 generation and 34.81 including requests. Three exact edits reached 57.48 generation. All answers matched. These 2K timing results apply to the original control. Measure the workstation profiles separately.

The [thinking comparison](../quality/ista127/README.md) held six prompts fixed. Acceptance fell from 81.5% Off to 60.3% at 512. In the five streams with complete counters, the reasoning phase accepted 53.5% versus 88.9% on the visible answer. Keep the 512 accuracy control. The [host profile](../jetson/ista128/README.md) identified repeated graph setup before uploads. The new scheduler reused 2,570 of 2,624 eligible draft graphs without bypassing topology checks.

**Accuracy across all three banks** — [Matched first attempts](../quality/ista126/README.md) with one example and specialist 512 solved 19/20 synthetic repairs for ISTA and 11/20 for GA1A. Direct Off solved 12 and 11 respectively and delivered more fixes per hour. Run `python3 -B -m ista.repairs --all-first`. The [full replay](../quality/ista131/README.md) on the latest build reproduced all 20 visible answers at 40.40 generation tokens/s with no cutoffs. Draft acceptance measured 54.09% during reasoning and 87.64% during the visible answer. Keep the long-code benchmark separate.

**Dense projections** — [Round 116](../jetson/ista116/README.md) raised ISTA to 43.03 generation tokens/s and 41.09 with request overhead. The new Q8_0 branch applies only to five positions at 256 → 8,192. The [two-row IQ4_XS comparison](../jetson/ista120/README.md) then reached 44.15 tokens/s. Keep this build isolated.

**Alternative repairs** — The [CPU branch replay](../quality/ista113/README.md) kept all 14 ISTA solves in an estimated 122 seconds on used projects. On [six fresh projects](../quality/ista114/README.md), three conditional attempts lost to specialist 512 alone, 4 vs 5, and took longer. [Extra examples](../quality/ista115/README.md) also regressed. Keep the one-example guided 512 control. For supervised experiments only, `repair_branches(question, include_focused=True)` in [repair.py](repair.py) yields the direct payload on first iteration. Send the trusted host check's boolean verdict for each attempt. True stops with the style to verify independently. False yields the next payload or stops with no selection. Use False for include_focused to skip the middle prompt. The iterator never runs a model or a test.

**Written repairs** — On [14 unseen projects](../quality/ista112/README.md#matched-results-across-the-two-unseen-sets), ISTA with GA1A specialist guidance and 512 thinking tokens passed 14/14 first attempts against 9/14 on IQ1_M with the same guidance. ISTA took 270 seconds including grading against 225. Direct Off was faster at 11/14 in 75 seconds. A [conditional retry replay](../quality/ista110/README.md#secondary-retry-replay) brought ISTA to 13/14 in 106 seconds. Keep production defaults unchanged. These are short synthetic Python projects.

Use `python3 -B -m ista.repairs` for the matched scores. For an isolated Python repair request, [repair_request](repair.py) builds the specialist 512 payload from a complete task with a caller, a broken helper and a checked example. For the direct control use `repair_request(question, style="direct", budget=0)`. The helper prepares a request without reading projects, sending data or running proposed code. Retain the 2K input-size check and the [supervised lab procedure](../quality/ista110/README.md#reproduce) when running a comparison.

**Earlier [Round 124 control](../jetson/ista124/README.md).** With the [last two down projections](../jetson/ista123/README.md) and three remaining gate/up pairs, all 40 layers have custom paths for five-position verification. It matched all six long answers and three edits, with unchanged proposal counts. The gain is specific to this 2K test. The owner service stays on 32K IQ1_M.

| Step | Long generation tokens/s | With requests | Generation ms/pass |
| --- | ---: | ---: | ---: |
| Original ISTA, Round 96 | 32.54 | 31.41 | 115.71 |
| Same control repeated, Round 99 | 32.46 | 31.34 | 115.98 |
| IQ3_S down, Round 99 | 36.85 | 35.41 | 102.16 |
| IQ2_XS gate/up, Round 101 | 38.54 | 36.98 | 97.69 |
| IQ3_S gate/up, Round 103 | 39.70 | 38.04 | 94.83 |
| IQ2_S gate/up, Round 107 | 40.20 | 38.49 | 93.66 |
| Q8_0 dense, Round 116 | 43.03 | 41.09 | 87.50 |
| IQ4_XS dense, Round 120 | 44.15 | 42.13 | 85.28 |
| IQ3_XXS down, Round 123 | 44.74 | 42.66 | 84.14 |
| IQ1_S gate/up, Round 124 | 45.14 | 43.00 | 83.40 |
| Four-row IQ2_XXS, Round 129 | 45.32 | 43.17 | 83.07 |
| Separate draft scheduler, Round 130 | 45.94 | 43.72 | 81.96 |
| Project milestone at current acceptance | 47.37 | Require improvement | 79.48 |

Use the [R129 CUDA](../results/2026-12-18/lab-130/ista130/pairs/cuda.txt) and [R130 engine](../results/2026-12-18/lab-130/ista130/pairs/qualification.txt) together for the next isolated control. Preserve [Round 96](../results/2026-12-17/lab-96/pairs/summary.json). Long generation still needs 2.48 ms/pass for 47.37 and 6.66 ms/pass for 50 at current acceptance. At fixed pass time, 50 requires at most 1,387 passes for the same 5,685 tokens, about 77.36% acceptance. The six specialist 512 repairs would need 15.55 ms/pass saved or about 79.84% acceptance. These projections assume depth four and unchanged output lengths.

Run `python3 -B -m ista.progress` to rescore the [retained steps](progress.py), verify control manifests and compare with the two reference rates. The original measurement and the latest results are separate runs. Use the paired gains to attribute a change to an individual kernel.

## Starting point

Frozen source commit `f5df44513bce6c091401337696d94e42a12b10ae`. The [installed baseline](BASELINE.md) and [Round 96 evidence](../jetson/ista96/README.md) are the controls. Preserve both. All Round 96 quality tasks are used.

| Six long Python requests | Production reference | Matched IQ1_M | Matched ISTA IQ2_S |
| --- | ---: | ---: | ---: |
| Context | 32,768 | 2,048 | 2,048 |
| Generation tokens/s | 52.63 | 51.53 | 32.54 |
| Including request overhead | 49.35 | 48.93 | 31.41 |
| Generation ms per pass | — | 73.36 | 115.71 |
| Accepted proposals | — | 69.4% | 69.0% |
| Exact edit ASTs | 3/3 | 3/3 | 3/3 |

[Deployment workload](../jetson/load86/README.md) · [Matched 2K comparison](../results/2026-12-17/lab-96/pairs/summary.json). A pass includes drafting, verification, sampling and waits. Profile before attributing the 42.36 ms difference. At the measured 5,685 tokens in 1,510 passes, matching 90% of 52.63 tokens/s requires about 79.5 ms per pass. That is an engineering target, not a prediction.

## Execution order

The owner resumed speed work after the harness comparison. Continue item 4 after the [scheduler experiment](../jetson/ista130/README.md). Remeasure the GPU timeline, resolve Q8_0 grid X 17 dispatch and inspect draft rejection by position on the specialist control before altering the draft policy. One agent owns the device at a time. Before each live step write the hypothesis, exact control, acceptance rule and rollback. Keep the [device procedure](../AGENTS.md#run-jetson-experiments-safely), [privacy rules](../PRIVACY.md) and [higher-risk boundaries](../ROADMAP.md#discussion-required). Use a fresh local and device output directory for every attempt. Commit reviewed evidence and decisions to local main, including negative results. Keep raw traces, logs, binaries and weights outside Git.

- [x] **0. Freeze the reference.** Record live service, hashes, original comparison and recovery. Verify the controls before and after every trial.
- [x] **1. Dedicated GPU profile.** [Round 97](../jetson/ista97/README.md) ranked costs using the [first measurement](#first-measurement). Record which slots, shapes, quantisation types and launch variants the trace can distinguish. Resolve ambiguous names with a separate dispatch counter or shape replay. Keep the unprofiled control.
- [x] **2. Extend down projections.** The [layer map](layers.csv) and [Round 97 profile](../jetson/ista97/README.md) identified 16 IQ3_S layers. [Round 98](../dot-experiment/ista98/README.md) qualified a 512 to 2,048 kernel. [Round 99](../jetson/ista99/README.md) confirmed the gain, taking eligible five-position layers from 22/40 to 38/40. Retain the generic fallback. Round 123 covered the last two IQ3_XXS layers.
- [x] **3. Specialise gate and up projections.** The [nine IQ2_XS pairs](../jetson/ista101/README.md) passed full model qualification. [IQ3_S mode 1](../dot-experiment/ista102/README.md) passed the seven pairs' standalone screen. [Round 103](../jetson/ista103/README.md) retained it. With 15 IQ2_XXS and three IQ1_M pairs already specialised, coverage reached 34/40 for five-position verification. [Round 107](../jetson/ista107/README.md) extended this to 37/40 with IQ2_S. Round 124 reached 40/40. Keep the generic path available for all unsupported layouts.
- [ ] **4. Investigate residual time.** Reprofile after each retained change. Check the [dense leads](#dense-projections). Separate output head, attention, routing, dequantisation, DFlash2, sampling, graph gaps, host waits and SSD faults. Only pursue measured costs. Check draft depth, physical batch and graph chunking individually if warranted. The [previous depth screen](../results/2026-12-17/lab-96/depth/summary.json) favoured four. Keep the same target, table, decoding and harness.
- [ ] **5. Confirm speed and capacity.** Repeat the paired qualification below. Measure first text, prompt throughput and edits separately. The [capacity screen](../jetson/ista132/README.md) reached 32K with three CPU-mapped expert layers and no prompt checkpoints. The [32K schedule](../jetson/ista133/README.md) qualified two in-memory checkpoints and batch 512 on long inputs. Test fresh multi-file input separately. A 2K gain never qualifies a 32K deployment. Keep memory and context changes separate from kernel comparisons.
- [x] **6. Isolated harness study by owner request.** Follow the [quality plan](#later-harness-study). Keep the original model and its successful settings available. No production switch, release or automatic replacement is part of this project.

## First measurement

**Hypothesis** — The additional mixed-precision expert formats account for a material part of ISTA's longer passes. Compare a steady-state ISTA CUDA trace against IQ1_M at identical Round 96 settings. Use the verified 2K, batch 128, Q8 depth four, r6 lab launcher with cold synthetic code and thinking off. Nsight Systems node traces or equivalent aggregate per-kernel GPU timing are diagnostic only. Capture decode away from prefill, warmup and teardown. Compare time per complete pass and kernel family, disclose gaps and distinguish summed kernel time from elapsed time. Require verified targets and library maps, actual generation, identifiable repeated passes, matching route and a clean guard and restoration. If capture pressure is unsafe, shorten the trace or use bounded instrumentation. Never weaken the RAM guard. Roll back by exiting the monitored process, restoring the unchanged owner model, releasing the lock and restoring the previously active gateway.

## Dense projections

The [profile](../jetson/ista97/README.md) puts 23.59 ms of the 42.96 ms traced gap between expert routing and reduction. Look beyond experts to close the remaining 19.37 ms. The [dense inventory](dense.csv) narrows the next two investigations.

- The 80 Q8_0 launches per pass at grid X 4,096 took 11.10 ms. Check whether they are the 40 attention and 40 feed-forward HC up weights, each 256 to 8,192.
- The 18 IQ4_XS launches at grid X 6,144 took 7.12 ms. Check the 18 QKV gate weights at 2,048 to 12,288.

The [Round 104 secondary analysis](../jetson/ista104/README.md) confirmed these dimensions and counts with bounded host counters and a second trace. The primary expert timing failed because all 20 intervals lacked one reduction marker. Compare equivalent work on the control, where the kernel name can differ. A total measured cost is an upper bound on what removing that operation entirely could save.

At the earlier checkpoint the Round 107 build needed 20.60 ms less per pass to match 51.53 tokens/s at current draft acceptance. For scale, subtracting the full 11.091 ms recorded in Round 104 for the largest dense group would yield about 45.6 tokens/s. That assumes a zero-cost kernel, unchanged acceptance and the same cost in the later build. It is an illustration, not a forecast or measured ceiling. Matching GA1A would require additional savings elsewhere.

## Qualification

1. For a new CUDA path use pinned sources, an isolated build and a trusted reference for that exact tensor type. Test at least two seeds, distinct, repeated, mixed, skipped and padded expert layouts and unsupported fallbacks. Require finite bit-identical outputs before loading a candidate. Warm up, alternate timing order and record regressions. A microbenchmark alone cannot establish a model speedup.
2. For model claims run at least three matched pairs in AB, BA, AB order on the six long tasks and three edits. A is the unchanged ISTA runtime or last accepted isolated ISTA build. B changes one variable. Match context, prompts, seed, greedy decoding, template, cache policy and token limits. Check actual dispatch, routes, prompt and output counts, answer hashes, finishes, exact edit ASTs and proposal counts against the same model for transparent changes. Preserve the 32.54 starting comparison even when A advances. Attribute no gain if parity fails. Never execute timing answers.
3. Prefer a repeatable pooled generation and request gain with at least two pair wins, no extra cutoffs, unchanged edits and no material edit slowdown. Divide total tokens by summed generation time. Include failed trials, RAM low, thermal peak, first text, wall time and startup separately. Always stop at 75 °C or below 1,200 MiB available.
4. **Speed milestone.** For this project use at least 47.37 generation tokens/s on the six long requests and at least 90% of the matched IQ1_M rate, with an end-to-end gain and intact correctness checks. Aim for 52+ and measure edits separately. If progress stalls, report the measured ceiling and next decision. The owner authorised a separate quality comparison before reaching the target.

## Later harness study

[Round 108](../quality/ista108/README.md) gave ISTA 2/12 direct, 3/12 guided and 8/12 guided with 512 thinking tokens. Three logic replies missed the requested format. The [compact prompt](../quality/ista109/README.md) lost a maths answer and gained none on ten fresh cases. Preserve guided Short as a research control. The [development and confirmation trials](../quality/ista110/README.md) and [harder repairs](../quality/ista112/README.md) completed the single-function comparison. All 20 initial repair cases, six branch cases and both choice sets are used. Next test fresh multi-file changes with independent callers, and measure which regression checks justify a retry. Keep the original acceptance criteria for speed.

Freeze fresh tasks, disjoint development and confirmation sets, tool permissions, scoring and wall/token budgets before inference. Compare both models with the same direct control and unchanged GA1A harness first. Then change one factor at a time within each model. Check the native template on multi-turn and tool messages, output instructions, specialist prompts, caller evidence, reasoning Off versus 512 and 1,536 tokens where the context permits, sampling and one feedback-based retry. Allow enough space for the visible answer. Validate actual reasoning signals without saving reasoning. Separate first-pass behaviour, delivery failures, cutoffs, verified corrections and tool costs. Use independent hidden helper and caller checks, supervised restricted grading and synthetic projects only. Include maths and logic alongside coding. Confirm any winning settings on untouched tasks and compare verified fixes per hour with the frozen GA1A reference.

## Record of work

- **17 December 2026** — Started from [Round 96](../jetson/ista96/README.md). Verified the owner service and froze the [control record](BASELINE.md).
- **17 December 2026** — [Matched profiling](../jetson/ista97/README.md) identified IQ3_S down as the largest recorded generic expert cost. [Mode 7](../dot-experiment/ista98/README.md) lowered mixed-route kernel time by about 72% on both seeds with exact results. This qualified the first paired run.
- **17 December 2026** — [Round 99](../jetson/ista99/README.md) won three of three long blocks. End-to-end throughput rose 12.97%. Keep this version in the lab only.
- **17 December 2026** — [Round 100](../dot-experiment/ista100/README.md) passed the standalone IQ2_XS gate/up screen. The roughly 57% mixed-layout saving applies to this operation. Round 101 measures the effect on full replies.
- **17 December 2026** — [Round 101](../jetson/ista101/README.md) added 4.63% generation throughput with unchanged results. [Round 102](../dot-experiment/ista102/README.md) cut IQ3_S gate/up mixed replay time by 49%.
- **17 December 2026** — [Round 103](../jetson/ista103/README.md) won all three pairs, adding 3.13% generation throughput. Six remaining generic gate/up pairs are IQ1_S or IQ2_S.
- **17 December 2026** — [Round 105](../dot-experiment/ista105/README.md) qualified IQ2_S gate/up mode 7 on synthetic projections. Check all three layers in the model.
- **17 December 2026** — [Round 106](../dot-experiment/ista106/README.md) prepared the Q8_0 replay offline. The [subsequent GPU replay](../dot-experiment/ista106/README.md#17-december-2026--resumed-after-the-harness-trials) qualified mode 9.
- **17 December 2026** — [Round 107](../jetson/ista107/README.md) added 1.38% generation throughput without changing answers. Use this build for the 2K harness study.
- **17 December 2026** — [Round 108](../quality/ista108/README.md) confirmed thinking signals on both packages. [Round 109](../quality/ista109/README.md) rejected compact wording at the same thinking budget.
- **17 December 2026** — [Rounds 110–111](../quality/ista110/README.md) compared seven settings, then locked the development winners before eight unseen repairs. [Round 112](../quality/ista112/README.md) rejected focused 256 on six harder tasks. Keep specialist 512 for first-pass accuracy and direct Off as the fast reference.
- **17 December 2026** — [Round 113](../quality/ista113/README.md) replayed shared immutable branches. [Round 114](../quality/ista114/README.md) found an early false acceptance on fresh tasks. [Round 115](../quality/ista115/README.md) lost two specialist solves with extra examples. Retain specialist 512 with one example in the lab.
- **17 December 2026** — [Round 116](../jetson/ista116/README.md) integrated Q8_0. The [first](../dot-experiment/ista117/README.md), [second](../dot-experiment/ista118/README.md) and [third](../dot-experiment/ista119/README.md) IQ4_XS screens led to [Round 120](../jetson/ista120/README.md) at 44.15 generation tokens/s.
- **17–18 December 2026** — [IQ3_XXS down](../dot-experiment/ista121/README.md) and [IQ1_S gate/up](../dot-experiment/ista122/README.md) qualified separately. [Round 123](../jetson/ista123/README.md) reached 44.74 and [Round 124](../jetson/ista124/README.md) reached 45.14. The [Round 125 profile](../jetson/ista125/README.md) measured 5.09 ms per pass outside recorded GPU kernels and copies.
- **18 December 2026** — [Round 126](../quality/ista126/README.md) confirmed six identical specialist answers on the faster build. The 39.97 tokens/s thinking replay accepted 60.3% of proposed tokens.
- **18 December 2026** — [Round 127](../quality/ista127/README.md) separated reasoning and answer acceptance. [Round 128](../jetson/ista128/README.md) located the three uploads and repeated graph setup. [Round 129](../jetson/ista129/README.md) reached 45.32 generation tokens/s and [Round 130](../jetson/ista130/README.md) reached 45.94.
- **18 December 2026** — [Round 131](../quality/ista131/README.md) verified all 20 specialist answer hashes and the original 19 solves. Reasoning accounted for 92.7% of rejected proposals.
