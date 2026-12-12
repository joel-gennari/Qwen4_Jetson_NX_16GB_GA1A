# Qwen4 improvement roadmap

Updated 12 December 2026 for the Jetson Orin NX 16 GB. These are proposed experiments. [Boost](jetson/profile.boost) stays at 32K with T7, Q8 DFlash2 depth three and thinking Off by default. [Wide](jetson/profile.wide) remains available at 48K.

**Throughput priority.** Repeat the [shared selector build](jetson/round11/TRIAL.md) against T7 on independent tasks, including quality, editing and memory checks. It reached 45.83 sustained tokens/s against 44.97 at the same clocks. The combined build reached 46.04, with just 0.45% incremental gain from replay. Keep the simpler candidate for the next comparison.

**Reasoning quality.** Review and freeze additional valid replacements for offer ranking before a new development comparison. Keep the original scores. On [six longer edits](quality/edits_more/README.md) Low saved about 27% overall, but both modes left one edit unresolved. Keep Low manual. [Round nine](quality/effort/README.md) found a large reduction on three simple edits but a lost patch and longer total wait on the choice tasks. Preserve the [18 held-out edits](quality/edits/README.md) until a candidate passes both development checks. [Upstream evidence](UPSTREAM.md)

| Goal | Current evidence | Decision rule |
| --- | --- | --- |
| Spend less time waiting for correct answers | [Full solved 6/12 repairs](quality/repairs/README.md). Auto saved 30% but lost two of those solves. | For automatic selection, retain every Full solve and cut total wait by at least 20% in each pass on fresh problems. Count retries. |
| Find the right code on the first attempt | [Keyword search found 4/12 targets](chat/UNSEEN.md). Mixed expansion found 3/12. | Improve top-four file and required-line coverage at the same byte budget. Preserve exact matches. |
| Read large inputs faster | [28,009 fresh source tokens took 87.46 s](results/2026-12-12/lab-06/t6/long.jsonl). A cached continuation took 1.08 s. | Aim for 10% less time to the first correct answer on both 20K and 28K. Report follow-ups separately. |
| Reach 50 sustained coding tokens/s | [45.03 generation, 43.07 end to end, 59.63 median editing](results/2026-12-12/lab-07/summary.tsv) | At the same 2,808 tokens, reduce generation from about 62.36 to 56.16 seconds. Check edits, quality and free RAM on every candidate. |

## First experiments · low effort

1. **Verified native effort.** [Rendered controls](results/2026-12-12/lab-09/probe.jsonl) confirmed that enabled thinking defaults to High and Low changes the input IDs. Keep `enable_thinking=true` with the requested `reasoning_effort`.
2. **Retain the current penalty.** Zero reduced wait on [three patch choices](results/2026-12-12/lab-09/penalty.jsonl) but increased it on [three line edits](results/2026-12-12/lab-09/dev_penalty.jsonl). Review repetition and repeated identifiers on longer edits before reconsidering.
3. **Keep Low experimental.** The [native effort comparison](quality/effort/README.md) kept the 1,536 reasoning and 3,072 total ceilings fixed. Resolve scoring gaps and check reply formatting on fresh development prompts before trying a 1,024 cap. Keep Off, Short and Full available.
4. **Separate formatting errors from coding errors.** A [three-letter grammar](results/2026-12-12/lab-09/format.jsonl) left Full without final text. Off gained no correct patches. Test a format constraint that activates after reasoning ends, first verifying the transition on synthetic examples. Preserve the [original plan](quality/repairs/PLAN.md).
5. **Measure where chat waits.** Use the [new stage timings](chat/README.md#keeping-it-fast) for planning, token counting, capacity checks, prompt processing, first final text and completion. Compare the current [send path](chat/server.py) with a local token estimate followed by exact validation near the context limit. Require identical fit decisions on boundary, Unicode, multi-turn and profile-switch tests. Keep exact counting if the gain is negligible or the estimator can undercount.

## Next experiments · moderate effort

6. **Grade real edits on fresh synthetic projects.** The [frozen suite](quality/edits/README.md) covers 18 held-out problems across Python, C++ and JavaScript. Only the separate development examples have run. Score format, line changes and reviewed behavior separately. Preserve the three Python regressions. Use the [restricted grader](quality/README.md) only for reviewed synthetic functions.
7. **Test Qwen's recommended sampling.** After the one-setting trials, compare the [published presets](https://huggingface.co/Qwen/Qwen4-35B-A3B#best-practices) with greedy for each mode. Use the same predeclared seeds across tasks. Track score variation, draft acceptance and total time per solved task. Positive temperature bypasses the [compact sampler](jetson/tune/compact.hpp), so report this as a quality tradeoff.
8. **Protect exact matches and improve conceptual search.** [Declaration tie-breaking](index/README.md#exact-declaration-coverage--2026-12-12) now keeps the definition in three targeted synthetic cases. Freeze private questions, expected files and line ranges locally before inspecting rankings. Compare [current retrieval](index/README.md) with a version that reserves one of four excerpts for a related definition or caller only when exact hits leave room. Hold the budget at 10,000 bytes. Check cold and warm latency and whether synthetic answers actually improve. Share aggregate measurements only.
9. **Check scoped fixes on broader questions.** [Optional symbol and module filters](memory/RECALL.md) removed 11 irrelevant recalls on eight synthetic questions. Test how often symptom-only queries omit the exact name. Keep explicit Save and Preview.
10. **Profile fresh input separately from generation.** At 20K and 28K, separate tokenizer time, NVMe table reads, page faults and GPU prompt evaluation. Compare first use after load, a new prompt on a warm model, a changed suffix and an identical-prefix continuation. Count rebuilt draft-window tokens over eight turns before adding checkpoints. If storage dominates, test prefetching only needed embedding rows. If GPU work dominates, trace the busiest prompt kernel. Confirm all four [long-context controls](ROUND7.md) and recheck 48K headroom.
11. **Compare edit lookup algorithms.** Test `ngram-mod` against the existing `ngram-simple` only if the pinned runtime and [router](jetson/router/ROUTING.md) support the combination. Keep depth three. Use edits with high and low source overlap plus unrelated new code. Require correct routing, equivalent edits, lower edit wall time and no coding regression.

## Larger engineering bets

12. **Defer the budgeted compact sampler.** The [isolated profile](jetson/tune/SAMPLER.md) found fallback throughout Full but just 1.97% of generation time in counting and done CPU sampling. Revisit only on evidence of higher cost. Preserve full sampling for forced endings, grammars and unsupported states. Require token parity through natural stops, forced endings, partial UTF-8, draft rollback and ties without storing reasoning.
13. **Speed up target verification.** The [CUDA timeline](jetson/round11/README.md) attributes 84.44% of one short generation sample to likely verification groups. The [shared expert selectors](dot-experiment/round11/README.md) and [replay specialization](dot-experiment/replay/README.md) each saved GPU time in standalone tests. Next test whether block-local selector tables also help the IQ2_XS and IQ2_S down projections at two through four positions. Preserve the existing arithmetic and require bitwise parity before inference.
14. **Measure host work before draft and verification.** The [same trace](jetson/round11/summary.json) showed only 0.10% in gaps directly between graph launches. Keep 512-node chunks. Two repeated 32 KiB uploads followed gaps totaling 3.12% of the trace. Time batch preparation and selector processing before changing the transfer path. Repeat the analysis separately on thinking and coding.
15. **Qualify upstream changes in isolation.** Compare the [pinned revision](snapshots/2026-12-12-boost/upstream) with one tagged candidate at a time. Check template, tokenizer, PLE, DFlash2 feature source, shortlist, cache reuse and SM87 dispatch using the [migration checklist](portability/README.md). Rebuild on a second board before public release, verify redistribution terms and choose a license. Keep binaries, model files and raw logs private.

## Lightning mode · to test later

- [ ] Qualify [Super on the Orin NX](POWER.md) during supervised maintenance. Verify the carrier, power supply, cooling and local recovery first. Confirm a reboot-free round trip between a regular setting and a GPU ceiling of **1,173 MHz** with the model loaded. The current image tops out at 918 MHz.
- [ ] Test a single **⚡ Lightning** toggle in Project Chat. Press once to request higher speed for one task. Press the same button again to disarm it or return to regular speed immediately, even mid-reply. Show the verified state. Give the terminal equivalent on and off controls.
- [ ] Verify automatic restoration on completion, cancellation, disconnect, timeout, overheating and crashes with an independent Jetson-side watchdog. Stop the workload if restoration fails. Measure sustained tokens/s, temperatures and throttling against regular speed before enabling the feature.

## What to skip for now

- **Retrying every malformed answer.** Replaying [pass one](results/2026-12-12/lab-08/first.jsonl) and the [repeat](results/2026-12-12/lab-08/repeat.jsonl) with Off first and Full only after an invalid patch would solve 5/12 in 319.57 and 316.26 seconds. Full alone solved 6/12 in 316.95 and 313.98 seconds. These estimates add recorded request times and assume no cache benefit. A well-formed wrong answer never triggers a retry.
- **Repeating rejected experiments unchanged.** [Adaptive drafting](jetson/round7/README.md) slowed coding and changed answers. [Separate Q4_K scratch space](jetson/round8/README.md) saved at most 0.212%. Keep both out of production.
- **Reflashing for Super.** The current MAXN installation has a 918 MHz GPU ceiling. Use the read-only status panel. Reserve a [Super trial](POWER.md) for separate maintenance with local recovery and verified cooling. Require supervised round trips, restoration on failures and a Jetson-side thermal cutoff before considering any one-request control.

## How to decide

Use [the experiment rules](AGENTS.md) and [round procedure](ROUND7.md). Declare the comparison and rollback first. Freeze prompts and cases. Use one workload at a time with the one-second guard. Alternate at least three matched baseline/candidate pairs for performance claims. Pool generated tokens over summed generation seconds. Also report wall time, routes, edit correctness, cutoffs, peak temperature and minimum available RAM. Restore the prior profile and serving state after trials.

For private projects, keep all queries, labels and excerpts local. Use synthetic prompts on the Jetson. Review the [privacy checklist](PRIVACY.md) before sharing.
