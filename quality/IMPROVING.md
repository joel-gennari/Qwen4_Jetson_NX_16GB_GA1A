# Improving coding results on a 16 GB Jetson

**Start with correct fixes per hour.** Count a fix only if it passes the required behavior and preserves existing checks. Include time spent on failures, prompt processing, thinking, tool calls, retries and verification. Report first-attempt solves alongside the final score so extra attempts are visible. Keep throughput and RAM as diagnostics.

## What the current build tells us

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
