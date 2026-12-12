# Improving coding results on a 16 GB Jetson

**Start with correct fixes per hour.** Count a fix only if it passes the required behavior and preserves existing checks. Include time spent on failures, prompt processing, thinking, tool calls, retries and verification. Report first-attempt solves alongside the final score so extra attempts are visible. Keep throughput and RAM as diagnostics.

## Two-file repairs on boost

**The first patch passed on 22 of 52 projects. Test feedback and Short retries raised that to 36.** This retrospective count uses four sets of synthetic Python bugs that were new when tested. Each first request supplied two broken functions and their caller. We counted a project once, only if both functions and the unchanged caller passed all visible and hidden checks.

| Fresh projects | Thinking off, first patch | With Short retries | Extra requests | Seconds before → after |
| --- | ---: | ---: | ---: | ---: |
| [Round 19 · independent set](../results/2026-12-12/lab-19/reasoning/summary.json) | 4/16 | 11/16 | 12 | 90.61 → 331.19 |
| [Round 21 · 512 tokens](../results/2026-12-13/lab-21/summary.json) | 9/12 | 10/12 | 3 | 63.33 → 102.12 |
| [Round 22 · four visible checks](../results/2026-12-13/lab-22/coverage.json) | 5/12 | 7/12 | 6 | 56.24 → 164.41 |
| [Round 23 · four visible checks](../results/2026-12-13/lab-23/search/summary.json) | 4/12 | 8/12 | 7 | 57.49 → 203.35 |
| **Total** | **22/52 (42%)** | **36/52 (69%)** | **28** | **267.68 → 801.07** |

Visible failures triggered at most one correction per selected function, with the previous code, two test outcomes and up to 512 reasoning tokens. **14 of the 30 initial misses were recovered.** All 22 initial successes survived. Nine of the 16 remaining misses passed visible checks. For example, [one implementation](budget21/README.md#fresh-multi-file-comparison) counted an extra minute after the last reading. Both examples missed it, so the model never got a chance to correct it.

That works out to **38 seconds per additional fix** and **296 → 162 fixes per measured hour** on these small tasks. Divide total solves by total request and grading hours, including failures. Neither total includes human review, transfer or loading. The first pass maximized throughput here. Retrying made sense when finishing a particular bug mattered more.

The sets varied in difficulty, visible checks and how a failing caller selected functions. The totals describe this mix. They combine extra attempts, feedback and thinking, so they cannot isolate a reasoning gain. We excluded development runs, extra input searches and the [Direct replay](norm23/README.md#direct-decoding-fallback). The [earlier thinking-only comparison](README.md) used just three functions on T7.

To verify the table from saved grades, run these commands at the project root. Compare `first` with `correction`, `512`, `4` and `four` respectively. Sum `solves`, `requests` and `total_s` for each column before rounding. The retry totals already include the first requests.

```sh
python3 -B -m quality.round19.reason_trial report --label reasoning
python3 -B -m quality.budget21.workflow report
python3 -B -m quality.probe22.coverage report
python3 -B -m quality.search23.workflow report
```

## Comparing models on the same bugs

The [external scores](../README.md#qwen4-and-claude-on-coding-benchmarks) give context for upstream Qwen4. To measure the gap on our workload, use a paired comparison.

1. Freeze a new set of synthetic projects, visible examples, independent regression tests and a scoring script before collecting answers. Keep the 52 used projects and 18 reserved edits out. Give every model the same files, task text and output rules. Keep hidden cases local.
2. Compare Jetson boost, the original Qwen4-35B-A3B checkpoint, Sonnet 5 and Opus 5. Record exact versions, precision, reasoning settings, output caps and time limits up front. For a precision comparison, match Qwen settings and decoding as closely as possible. Report runtime differences. Test Direct separately with only drafting switched on or off.
3. Score the first patch before giving each model the same opportunity to repair a visible failure. Use each model’s own failing output. Limit feedback to one retry per selected function. Review synthetic responses before [restricted grading](README.md). Keep tools disabled for this comparison. Evaluate file discovery and tool use separately with one common agent.
4. Report paired wins, losses and ties by project, uncertainty in the difference, format failures, cutoffs, hidden failures and end-to-end time per verified fix. Include failed requests. Claim an advantage only for the tested workload and budget. If the difference remains uncertain, publish the counts and leave the ranking open.

## What the current build tells us

- [Shorter targeted reasoning](budget21/README.md) kept 10/12 solves on a fresh set but lost two of the 11 earlier solves on replay. Keep 512 for reported failures. One more independent test can expose errors that both visible examples miss.
- [Layer looping](loop20/README.md) with v2.2 on this board reduced first-pass solves from 8 to 7 out of 12 at both extra depths. It also increased time. Keep one pass. The [published repair results](loop20/paired.md) leave open a different question about reducing thinking tokens.
- [Short on failed modules](round19/README.md#independent-short-result) improved 4 → 11 complete projects out of 16 in a new synthetic trial. It cost 34 seconds per additional solve and decreased throughput. Use the correction helper only when recovering the specific failure is worth the wait.
- [Round 19](round19/README.md) found a repeated accuracy gain by allowing a full Python function after two visible failures. Keep a strict attempt limit. Multi-file gains varied with output parsing, the worker subset and test coverage. In particular, an unchanged greedy retry returned identical answers on all 12 repeated joint requests in the first two sets.
- [Round 18 open-ended repairs](repair18/README.md) improved 10/24 → 14/24 on unseen Python expressions. Test the first answer and try one fresh implementation on failure. The standalone rewrite solved 10/24 and lost four first-pass successes. Using the visible checks to decide when to retry mattered. Accuracy improved at a cost of about 31 extra seconds across the set. Keep independent tests and stop after one retry.
- [Round 17 repair feedback](feedback17/README.md) recovered four solves on an existing 12-task menu. With the test supplied up front, exact replacement text gave four solves shared by all three orderings. A fifth unanimous choice was wrong. Require an independent check before accepting code.
- [Round 17 array replication](arrays17/README.md) removed two formatting failures and corrected neither answer. The 24 development questions and 16 replication questions are now used. Keep them out of future independent sets.

- On [three Python functions](README.md), thinking improved complete solutions from 0/3 to 3/3. Generation fell from 45.11 to 37.06 tokens/s and mean wait rose from 16.2 to 57.2 seconds. The added tokens cost more time than the change in rate. That small comparison predates the current boost build.
- On [12 patch choices](repairs/README.md), Full solved six. Off failed the format on ten. Retrying every malformed Off reply with Full [would have cost more than starting with Full](../ROADMAP.md#what-to-skip-for-now) and solved five. A retry needs new information.
- On [round 16](../jetson/round16/README.md), both builds passed 32/32 independent function inputs. Both missed negative filtering and stable ordering. A valid array can still contain wrong values. Measure syntax, contract compliance and behavior separately.
- A [native Low comparison](effort/README.md) produced three simple edits faster and lost a patch choice. An immediate grammar left no final answer with thinking enabled. Keep the existing manual controls while testing on fresh examples.

## Where improvements come from

| Method | Evidence | Implication for this board |
| --- | --- | --- |
| Better inputs and tests | The [local search trial](../index/README.md) recovered missing definitions at a fixed budget. Broad keyword expansion also [lost a fresh hit](../chat/UNSEEN.md). | Supply the failing assertion, relevant declaration and caller. Measure both retrieval and downstream solves. |
| Reasoning and sampling | [Qwen4’s model card](https://huggingface.co/Qwen/Qwen4-35B-A3B#thinking-control) distinguishes reasoning effort from decoding settings. A [length-control study](https://arxiv.org/abs/2602.09591) found intermediate lengths could perform best. | Test a single budget change first. Compare sampling presets later with matched seeds. Verify the pinned template actually honors the requested mode. |
| Training on successful repairs and ranking candidate patches | [SWE-Gym](https://arxiv.org/html/2412.21139v1) reports 20.6% resolved for a trained Qwen2.5-Coder-32B agent and 32.0% with a verifier on SWE-bench Verified. The latter used extra candidate generation and selection. | Try one evidence-based correction or candidate selection with cheap existing checks before training a second model. Include every attempt in the cost. |
| Learning from executable feedback | [Qwen3-Coder](https://qwenlm.github.io/blog/qwen3-coder/) and [Qwen3-Coder-Next](https://arxiv.org/abs/2603.00729) describe training on coding tasks with verifiable outcomes and environment feedback. | Curate reproducible bug reports and independent regression checks. If a recurring failure survives simpler fixes, train an adapter off-board on licensed examples. Hold out entire projects to test generalization. |
| Shorter reasoning through weight updates | In a [Qwen4 community experiment](https://github.com/CarlKho-Minerva/qwen4-short-thinking), all three adapter attempts missed the declared target. Native Low used about 22% fewer thinking tokens, with 1.1–1.3 points lower mean accuracy on two general knowledge and math sets. | A shorter response can lose a correct solution. These were not coding benchmarks. Keep native Low experimental here. |
| Repeating internal layers | A [paired Qwen4 FP8 study](https://huggingface.co/datasets/akhilaaa3/qwen4-35b-looped-vs-stock-eval) reported 100 versus 106 solves on 175 LiveCodeBench cases (p = 0.26) and about twice the decoding time on H100. | The result is uncertain and uses a different runtime. Extra internal computation does not stop an editor retry loop. |
| Retaining more weight precision | [IQ2_XXS](../QUALITY_AND_SSD.md) adds about 1.05 GB to the main file over IQ1_M. The [early local sweep](../ROADMAP.md#model-drafting-and-routing) gave it fewer short checks despite small improvements in external evaluations. | Compare at equal context and sampling only if both fit safely. Recheck memory pressure, acceptance and actual coding solves. |

A low-rank adapter (LoRA) learns small updates to selected weight matrices. Supervised fine-tuning can teach a repair pattern. Preference tuning can favor a correct concise patch over a plausible failure. Reinforcement learning can reward passing isolated tests. Each relies on good examples or a reliable grader. Train from a compatible higher-precision checkpoint, keep the original intact, then [requalify](../portability/README.md) the converted model, tokenizer, template, mapped table, draft acceptance and memory. This repository ships no trained adapter. Search, saved notes and draft acceleration leave the target weights unchanged.

## Keep retry loops bounded

1. **One reply runs long.** Reserve space for the final patch. Use a reasoning allowance, a total output cap and a request timeout. [Project Chat](../chat/README.md#thinking) already limits Short and Full to 512 and 1,536 thinking tokens within 3,072 total. Direct API clients supply their own settings.
2. **An agent repeats a failed action.** At the client, track the proposed diff, failing checks and tool outcome. Stop on the same failure with the same diff, a repeated tool call with no changed input, or a deadline. Allow one correction only when new evidence is available. Return the failing check and unresolved question. A repeated identifier in correct code is a poor reason to interrupt generation.
3. **Verification has limits.** Keep tests independent of the proposed edit. Review file and command access. Use disposable projects and isolated checks. Never execute timing answers. These session rules are recommendations for clients, not controls enforced by the gateway.

## Next local comparison

**[Round 17 results](arrays17/README.md) are available.** The original comparison plan follows. Freeze 24 new synthetic array tasks before collecting answers. Balance negative values, stable ties, empty inputs and boundary conditions. Include combinations and controls. Exclude prior prompts, the four confirmation cases and the 18 held-out edits. Score normal stop and exact JSON integer values and order, rejecting booleans, floats, wrappers and fences. No code execution is necessary.

Compare Off with native Low using the same boost profile, greedy seed 1, penalty 1.5, disabled prompt reuse, 3,072 total token limit and 90-second request deadline. Give Low a 1,536 reasoning cap. Check the rendered modes and record the presence of reasoning without storing it. Alternate order across pairs. Follow the [guard and restoration procedure](../AGENTS.md#run-jetson-experiments-safely).

Advance Low to a fresh replication only if it gains at least two solves, retains all Off solves, adds no format failures or cutoffs and improves solves per hour. Report paired wins and losses, median and worst wait, tokens, peak temperature and minimum available memory. An accuracy win with a slower solve rate may justify a manual choice for hard tasks. Keep defaults unchanged. A later patch trial should compare one attempt with one test-informed correction under the same overall deadline.
