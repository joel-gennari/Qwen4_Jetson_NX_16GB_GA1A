# Qwen4 improvement roadmap

Updated 12 December 2026 for the Jetson Orin NX 16 GB. These are proposed experiments. [Boost](jetson/profile.boost) stays at 32K with T7, Q8 DFlash2 depth three and thinking Off by default. [Wide](jetson/profile.wide) remains available at 48K.

**Next priority.** Test whether native Low helps on more varied development edits, including multi-file changes, and check for format failures. Keep it manual. [Round nine](quality/effort/README.md) found a large reduction on three simple edits but a lost patch and longer total wait on the choice tasks. Preserve the [18 held-out edits](quality/edits/README.md) until a candidate passes both development checks. [Upstream evidence](UPSTREAM.md)

| Goal | Current evidence | Decision rule |
| --- | --- | --- |
| Spend less time waiting for correct answers | [Full solved 6/12 repairs](quality/repairs/README.md). Auto saved 30% but lost two of those solves. | For automatic selection, retain every Full solve and cut total wait by at least 20% in each pass on fresh problems. Count retries. |
| Find the right code on the first attempt | [Keyword search found 4/12 targets](chat/UNSEEN.md). Mixed expansion found 3/12. | Improve top-four file and required-line coverage at the same byte budget. Preserve exact matches. |
| Read large inputs faster | [28,009 fresh source tokens took 87.46 s](results/2026-12-12/lab-06/t6/long.jsonl). A cached continuation took 1.08 s. | Aim for 10% less time to the first correct answer on both 20K and 28K. Report follow-ups separately. |
| Reach 50 sustained coding tokens/s | [45.03 generation, 43.07 end to end, 59.63 median editing](results/2026-12-12/lab-07/summary.tsv) | At the same 2,808 tokens, reduce generation from about 62.36 to 56.16 seconds. Check edits, quality and free RAM on every candidate. |

## First experiments · low effort

1. **Verified native effort.** [Rendered controls](results/2026-12-12/lab-09/probe.jsonl) confirmed that enabled thinking defaults to High and Low changes the input IDs. Keep `enable_thinking=true` with the requested `reasoning_effort`.
2. **Retain the current penalty.** Zero reduced wait on [three patch choices](results/2026-12-12/lab-09/penalty.jsonl) but increased it on [three line edits](results/2026-12-12/lab-09/dev_penalty.jsonl). Review repetition and repeated identifiers on longer edits before reconsidering.
3. **Keep Low experimental.** The [native effort comparison](quality/effort/README.md) kept the 1,536 reasoning and 3,072 total ceilings fixed. Test more diverse development prompts before trying a 1,024 cap. Keep Off, Short and Full available.
4. **Separate formatting errors from coding errors.** A [three-letter grammar](results/2026-12-12/lab-09/format.jsonl) left Full without final text. Off gained no correct patches. Test a format constraint that activates after reasoning ends, first verifying the transition on synthetic examples. Preserve the [original plan](quality/repairs/PLAN.md).
5. **Measure where chat waits.** Use the [new stage timings](chat/README.md#keeping-it-fast) for planning, token counting, capacity checks, prompt processing, first final text and completion. Compare the current [send path](chat/server.py) with a local token estimate followed by exact validation near the context limit. Require identical fit decisions on boundary, Unicode, multi-turn and profile-switch tests. Keep exact counting if the gain is negligible or the estimator can undercount.

## Next experiments · moderate effort

6. **Grade real edits on fresh synthetic projects.** The [frozen suite](quality/edits/README.md) covers 18 held-out problems across Python, C++ and JavaScript. Only the separate development examples have run. Score format, line changes and reviewed behavior separately. Preserve the three Python regressions. Use the [restricted grader](quality/README.md) only for reviewed synthetic functions.
7. **Test Qwen's recommended sampling.** After the one-setting trials, compare the [published presets](https://huggingface.co/Qwen/Qwen4-35B-A3B#best-practices) with greedy for each mode. Use the same predeclared seeds across tasks. Track score variation, draft acceptance and total time per solved task. Positive temperature bypasses the [compact sampler](jetson/tune/compact.hpp), so report this as a quality tradeoff.
8. **Protect exact matches and improve conceptual search.** Freeze private questions, expected files and line ranges locally before inspecting rankings. Compare [current retrieval](index/README.md) with a version that reserves one of four excerpts for a related definition or caller only when exact hits leave room. Hold the budget at 10,000 bytes. Check cold and warm latency and whether synthetic answers actually improve. Share aggregate measurements only.
9. **Check scoped fixes on broader questions.** [Optional symbol and module filters](memory/RECALL.md) removed 11 irrelevant recalls on eight synthetic questions. Test how often symptom-only queries omit the exact name. Keep explicit Save and Preview.
10. **Profile fresh input separately from generation.** At 20K and 28K, separate tokenizer time, NVMe table reads, page faults and GPU prompt evaluation. Compare first use after load, a new prompt on a warm model, a changed suffix and an identical-prefix continuation. Count rebuilt draft-window tokens over eight turns before adding checkpoints. If storage dominates, test prefetching only needed embedding rows. If GPU work dominates, trace the busiest prompt kernel. Confirm all four [long-context controls](ROUND7.md) and recheck 48K headroom.
11. **Compare edit lookup algorithms.** Test `ngram-mod` against the existing `ngram-simple` only if the pinned runtime and [router](jetson/router/ROUTING.md) support the combination. Keep depth three. Use edits with high and low source overlap plus unrelated new code. Require correct routing, equivalent edits, lower edit wall time and no coding regression.

## Larger engineering bets

12. **Defer the budgeted compact sampler.** The [isolated profile](jetson/tune/SAMPLER.md) found fallback throughout Full but just 1.97% of generation time in counting and done CPU sampling. Revisit only on evidence of higher cost. Preserve full sampling for forced endings, grammars and unsupported states. Require token parity through natural stops, forced endings, partial UTF-8, draft rollback and ties without storing reasoning.
13. **Optimize fused IQ2_XXS first.** It occupied 17.99% of summed kernel durations in the [T7 trace](jetson/round8/README.md). Measure repeated weight reads and register pressure for two to four verification positions. Try reusing decoded weights across positions for the same expert. Require finite bitwise parity, a faster microbenchmark and a gain on full requests. A 10% time reduction in that kernel would save only about 1.8% of the sampled GPU time.
14. **Reduce overhead per verified token.** Measure draft, verification, CPU synchronization and gaps between CUDA graphs for reasoning and coding separately. If gaps matter, compare one graph boundary change against the current 512-node chunks. If repeated activation quantization dominates a group of operations, test sharing a conversion across identical inputs. Verify the same routes, output IDs and memory headroom.
15. **Qualify upstream changes in isolation.** Compare the [pinned revision](snapshots/2026-12-12-boost/upstream) with one tagged candidate at a time. Check template, tokenizer, PLE, DFlash2 feature source, shortlist, cache reuse and SM87 dispatch using the [migration checklist](portability/README.md). Rebuild on a second board before public release, verify redistribution terms and choose a license. Keep binaries, model files and raw logs private.

## What to skip for now

- **Retrying every malformed answer.** Replaying [pass one](results/2026-12-12/lab-08/first.jsonl) and the [repeat](results/2026-12-12/lab-08/repeat.jsonl) with Off first and Full only after an invalid patch would solve 5/12 in 319.57 and 316.26 seconds. Full alone solved 6/12 in 316.95 and 313.98 seconds. These estimates add recorded request times and assume no cache benefit. A well-formed wrong answer never triggers a retry.
- **Repeating rejected experiments unchanged.** [Adaptive drafting](jetson/round7/README.md) slowed coding and changed answers. [Separate Q4_K scratch space](jetson/round8/README.md) saved at most 0.212%. Keep both out of production.
- **Reflashing for Super.** The current MAXN installation has a 918 MHz GPU ceiling. Reserve a [Super trial](POWER.md) for separate maintenance with local recovery and verified cooling.

## How to decide

Use [the experiment rules](AGENTS.md) and [round procedure](ROUND7.md). Declare the comparison and rollback first. Freeze prompts and cases. Use one workload at a time with the one-second guard. Alternate at least three matched baseline/candidate pairs for performance claims. Pool generated tokens over summed generation seconds. Also report wall time, routes, edit correctness, cutoffs, peak temperature and minimum available RAM. Restore the prior profile and serving state after trials.

For private projects, keep all queries, labels and excerpts local. Use synthetic prompts on the Jetson. Review the [privacy checklist](PRIVACY.md) before sharing.
