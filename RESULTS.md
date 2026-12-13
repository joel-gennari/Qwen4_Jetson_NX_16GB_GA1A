# Results guide · 2026-12-13

**Coding accuracy on boost** rose from **22/52 first patches to 36/52 with Short corrections** across [four sets of synthetic two-file Python repairs](quality/IMPROVING.md#two-file-repairs-on-boost). Model and grading time rose from 268 to 801 seconds. The [comparison with Claude](README.md#qwen4-and-claude-on-coding-benchmarks) covers upstream Qwen4. The Jetson has no matched score on those benchmarks.

**The promoted 32K build generated 49.71 tokens/s across six longer coding requests, up 14.6% from 43.38 on T7.** The [paired comparison](results/2026-12-12/lab-16/confirmation/compare/summary.json) gave 51.37 on the original trio and 47.83 on the newer trio. Including request overhead, the combined rate was 46.91 tokens/s. These are isolated measurements of the deployed configuration. The [live verification](results/2026-12-12/lab-16/live/live.jsonl) checks outputs and routes.

The [first comparison](results/2026-12-12/lab-16/compare/summary.json) fixed both existing failures but lost a JSON solve. [Revised guidance](jetson/contracts16/README.md) passed the [confirmation criteria](jetson/round16/README.md). Compare to [the historical live T7 run](results/2026-12-12/lab-07/summary.tsv) only on like workloads. The longer answers changed with depth.

| Question | Evidence and outcome |
| --- | --- |
| Can prompt chunks change the answer? | [12 fresh repairs](quality/adaptive29/README.md) with drafting solved 3 at standard, 4 at adaptive and 5 at fixed 128. Total time 39.54, 38.38 and 42.96 s. Direct tied at 4 with a gain and a loss. Keep adaptive opt-in. |
| Does Direct for only one phase help? | [Four selected Short repairs](quality/selective28/README.md) gave 2 solves in 72 s on automatic. Direct answer, Direct reasoning and full Direct each solved one, in 82/146/157 s. No phase controls in chat. |
| Can the review wait? | [Offline replay](quality/fallback28/README.md) chose 6 reviews on 12 tasks and retained 9/12 in an estimated 139 vs 227 s. The same rule lost one net solve on the earlier 30 vs reviewing all. Check manually before another question. |
| Can a fresh review help? | [12 new repairs](quality/review27/README.md) gave 5 initial solves, 6 with a quick review and 9 with Short review. Time rose 29 → 63 → 227 s. One initial success regressed on the earlier 30. Keep originals visible and both controls off by default. |
| Can greedy drafting change correctness? | [Startup depths 1–4](quality/accuracy26/README.md) solved 6/4/5/4 of eight selected repairs vs Direct 6. Depth one changed two answers without losing a solve. Enabling edit lookup changed none of the 32 corresponding answers. |
| Does the Direct gain transfer to 32K? | [Same process](quality/direct25/README.md) recovered one of two historical gains. On fresh one-line repairs it gained two with Off (17/30 → 19/30) and lost two with Short (5/6 → 3/6). Drafting won for verified fixes per hour in both comparisons. |
| Can we avoid the 50 s reload? | [32K resident mode](jetson/resident24/README.md) paid 49.42 s once for six turns. [Three uncached pairs](quality/switch24/README.md) confirmed zero proposals for Direct and identical answers, 4.19 → 9.07 s combined request time. |
| Does a preplanned search help? | [12 new projects](quality/search23/README.md) gave 4 initial fixes, 8 with Short corrections and 9 with 942 more checks plus one extra request. One hidden bug remained undetected. An exploratory [wider list range](quality/search23/README.md#exploratory-wider-values) found it, reaching 10/12. |
| Is the slower control useful? | [Previously seen corrections](quality/norm23/README.md#direct-decoding-fallback) reached 12/12 projects in 398 seconds with Direct decoding vs 10/12 in 233 on boost. Excludes switching. Multiple settings differed. Keep the 4K lab opt-in. |
| Should this board use more experts? | [Native coding](quality/norm23/README.md) with 8, 16 and calibrated 16 solved 5/4/4 of 12 on development and 8/8/6 on confirmation. Four experts with and without calibration also lost solves on development. Keep eight. The [Short diagnostic](quality/norm23/README.md#short-repairs) also favored eight for time and matched or exceeded both alternatives for solves. |
| Do extra checks improve fixes? | [Two and four visible examples](quality/probe22/README.md#failure-detection-on-boost) both reached 7/12 from 5. An exploratory small-input sweep raised this to 9 in 54 additional seconds. |
| Which eight-layer region helped? | [12–19, 16–23 and 20–27](quality/probe22/README.md#eight-layer-placement) all scored 5/12 vs 4/12. All recovered the same cutoff and reduced fixes/hour. |
| Do expert choices change? | [Original 12–27 adapter](quality/probe22/README.md#expert-selection) changed 165 of 704 generated-token sets between passes one and two. All zero-carry controls matched. |
| Can we repeat just the routed experts? | [Four layers](quality/probe22/README.md#expert-only-recurrence) with a fixed second step tied 10/12. Fitting the routing adjustment lost one. No deployment. |
| Is 256 enough for failed functions? | [12 fresh projects](results/2026-12-13/lab-21/summary.json) gave 9/12 initially, 9 with Off and 10 with either reasoning budget. The [secondary replay](results/2026-12-13/lab-21/history.json) lost two projects at 256, so keep 512. |
| Can looping save reasoning on repairs? | [Three paired corrections](results/2026-12-13/lab-21/depth.json) passed at both depths. Three passes reduced estimated non-answer tokens 15% while requests and grading took 58% longer. Keep boost. |
| Does repeating internal layers help? | [12 first-pass functions](quality/loop20/README.md) with thinking and drafting disabled. One, two and three passes solved 8, 7 and 7 in 128, 170 and 221 seconds. No promotion. |
| Can chat switch budgets on a reported bug? | [Live boost check](results/2026-12-13/lab-20/chat.jsonl) confirmed Off → Short → Off. The [probe](chat/check_failure.py) checks an actual reasoning signal, without scoring answer quality. |
| What if a failing module gets a reasoning budget? | [Independent Short comparison](quality/round19/README.md#independent-short-result) increased complete projects from 4 to 11 of 16. All 11 survived extra checks. Total time rose 91 → 331 s. Fewer complete projects per measured hour. |
| Can a longer retry help? | [Independent logic trial](results/2026-12-12/lab-19/logic_check/summary.json) improved 5/16 → 11/16 after the one-line workflow. Time 74 → 119 s. The first answer alone solved four in 42 s. |
| Does a retry fix two modules together? | [Project replication](results/2026-12-12/lab-19/projects_check/summary.json) gave 5/12 → 8/12. One gain was packaging and one avoided a blocked method. [Harder projects](results/2026-12-12/lab-19/projects_hard/summary.json) stayed at 8. [Seeded GA1A regressions](results/2026-12-12/lab-19/projects_history/layout.json) stayed at 1/3 allowing two blocks. |
| Can Qwen write a Python fix without a menu? | [Conditional rewrite](quality/repair18/README.md) improved 20/40 → 25/40 in development and 10/24 → 14/24 on independent tasks. The latter used 12 retries and 50% more measured time. Three logic errors and one cutoff recovered. All 14 solves passed [additional cases](results/2026-12-12/lab-18/replication/extra.json). |
| Does valid JSON mean correct values? | [Array replication](quality/arrays17/README.md) gave 5/16 in each mode. Constraining Off to integer lists removed two format failures without correcting either calculation. |
| Can test feedback help patch choice? | [12 repair tasks](quality/feedback17/README.md) improved 0 → 4 with one filtered retry. Direct filtered letters solved 6, 1 and 4 across orderings. Returning exact fragments solved 4, 8 and 6, with four shared solves. Development only. |
| Can an editor use the gateway? | [Cline CLI 2.14.0](chat/CLINE.md#what-has-been-tested) completed two streamed turns and a file read with a scripted model on loopback HTTPS. Live agent correctness remains open. |
| Which model fits? | [Initial sweeps](results/2026-12-12/summary.tsv) and [tradeoffs](QUALITY_AND_SSD.md) cover the three quants and early draft choices. |
| Can editing reuse text? | [Coding experiments](results/2026-12-12/coding-02/) and [routing](results/2026-12-12/auto-03/) separate generation from copying existing text. |
| What improved throughput? | [GPU and CPU experiments](results/2026-12-12/tune-04/), [32K](results/2026-12-12/context-05/), [T6](results/2026-12-12/lab-06/) and [T7](results/2026-12-12/lab-07/summary.tsv). Adaptive drafting regressed. Short editing slipped from 60.28 to 59.63 tokens/s. |
| Can the current board go faster? | [Three builds at 918 MHz](jetson/round11/TRIAL.md) reached 44.97, 45.83 and 46.04 sustained tokens/s. All 33 replies matched T7. The repeat below missed the full acceptance criteria. |
| Do shared selectors help on new code? | [Round 12](jetson/round12/README.md) improved 45.06 → 45.81 on the original trio and 41.73 → 42.50 on three new requests. Both builds failed the quota function check. T7 stayed selected in that round. |
| Which kernels qualified? | [Grouped down](dot-experiment/down12/README.md) and [striped Q4_K](dot-experiment/verify12/README.md) missed their timing criteria. [Five-position verification](dot-experiment/five12/README.md) improved three isolated operations by 8.10–19.75%. |
| Does depth four help? | [Five-position CUDA](jetson/five12/README.md) lifted 44.51 → 47.30 and 40.26 → 42.80 tokens/s against the depth-four fallback. Both arms missed quota and calendar. Answers were longer overall than at depth three, with higher completion times. |
| Could we improve draft acceptance? | [Presence penalty diagnostic](jetson/shadow13/README.md) put more accepted tokens at risk than it could immediately recover in each trio. A separate [expected-prefix calculation](jetson/prefix15/README.md) also missed its threshold. Both kept choices unchanged. |
| What did the smaller lookup table save? | [IQ1_M selectors](dot-experiment/iq13/README.md) reduced the five-position kernel time by 30.07%. The previous [trace](results/2026-12-12/lab-13/dispatch/operators.tsv) spent 7.41% of summed kernel time on the generic operation. |
| Does expert reuse help? | [Route counts](dot-experiment/reuse13/README.md) showed roughly 40% repeats. [Fused pairing](dot-experiment/group14/README.md) regressed on distinct inputs. [Down pairing](dot-experiment/down14/README.md) passed only on IQ2_XS. The [smaller Q8_0 buffer](dot-experiment/q814/README.md) missed its 10% threshold. |
| Were the reuse kernels active? | [Dispatch checks](jetson/five12/README.md#checking-the-profiler) found missing records in two traces. [Device counters](dot-experiment/count15/README.md) verified all four totals on a separate complete request. Only uninstrumented runs contribute rates. |
| Do CUDA graph launches explain the gap? | [T7 timeline](jetson/round11/README.md) found only 0.10% of the trace in gaps directly between launches. Likely target verification groups covered 84.44%. |
| Can longer inputs work? | [Capacity and speed](ROUND7.md). 44,006 source tokens fit in 48K, but the initial answer took 165 seconds. |
| Does search help? | [Three retrieved files](results/2026-12-12/lab-06/search.jsonl) answered a synthetic inventory question in 1.94 seconds, versus 87.46 for the whole 28K input. Mixed semantic search lost a hit on [fresh queries](chat/UNSEEN.md). |
| Can search include the definition when the right file is already selected? | [Three synthetic examples](index/README.md#exact-declaration-coverage--2026-12-12) improved from 0/3 to 3/3 required declarations at the same 10 KB budget. No inference quality claim. |
| Does thinking help? | [Quality report](quality/README.md). Three complete solutions with thinking, zero without. Even with two forbidden dependencies supplied, the ordinary answers passed 19/38 versus 38/38. Pooled generation fell from 45.11 to 37.06 tokens/s including reasoning. Mean latency rose from 16.2 to 57.2 seconds. The 360 stress cases test those same six answers. |
| Which reasoning budget worked best? | [Repair trial](quality/repairs/README.md). Full solved 6/12, Short 3/12 and Off 0/12 in both passes. Ten Off replies failed the format check. Automatic selection retained 4/6 Full solves. |
| Is native Low faster? | [Development comparison](quality/effort/README.md). All three line edits matched in 6.63 s versus 16.34 s on High. Low missed one of three patch formats and took longer overall on those tasks. Zero penalty also gave mixed results. |
| What about multi-line edits? | [Six edits in two orders](quality/edits_more/README.md). Low saved 26.96% and 26.62% total time with a higher median. Both modes matched 5/6 edits per pass. One remained unscored. |
| Is CPU sampling worth changing? | [First guarded pair](jetson/tune/SAMPLER.md). Full spent 555 ms of thread CPU time in sampling during 28.21 s of generation. Below the 5% threshold. |
| Can saved fixes avoid unrelated matches? | [Eight synthetic questions](memory/RECALL.md). Explicit scopes returned 14/14 expected notes with zero irrelevant recalls, compared with 13/14 and 11 irrelevant recalls. |
| Would retrying invalid Off replies help? | [Retrospective replay](ROADMAP.md#what-to-skip-for-now). Off plus Full on format failures would solve 5/12 and take longer than Full alone in both passes, assuming no cache benefit. |
| Can the Q4_K kernel skip a barrier? | [T7 trace and standalone GPU probe](jetson/round8/README.md). All output bits matched. The best median reduction was 0.212%, below the 1% criterion. Retained T7. |
| What was rejected? | [Journal](JOURNAL.md), [hardware](HARDWARE.md), [power](POWER.md) and [bare-metal review](BARE_METAL.md). |

See the [quality research and next test](quality/IMPROVING.md) for the shift toward correct fixes per hour.

## Standalone workload check

A local-only smoke test used three existing Git roots. The registry and actual code remain outside this checkout. The first column counts eligible tracked working files, excluding ignored types, generated content and blocked paths. Each search returned four focused and eight wider excerpts. Counts include framing and the question, without chat history.

| Checkout | Eligible files | Focused tokens | Wider tokens |
| --- | ---: | ---: | ---: |
| A | 2,290 | 2,241 | 9,856 |
| B | 645 | 2,884 | 13,215 |
| C | 365 | 2,843 | 12,454 |

The middle checkout changed since the earlier 644-file measurement. This run refreshed 19 entries there. Only local query sizing was tested. No private code was sent to the model or put into the benchmark fixtures.

The 609 original files in [results](results/) are accounted for by the [digest list](snapshots/2026-12-12-boost/results.sha256). Search diagnostics and device microbenchmarks also live alongside their implementations in [index](index/) and [dot-experiment](dot-experiment/).
