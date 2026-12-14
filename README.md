# GA1A · Qwen4 on Jetson Orin NX 16 GB

**Qwen4 solved 20 of 32 Python tasks when it wrote a short plan before coding, up from 14 with a direct answer.** That’s a gain of **18.75 percentage points** on these tasks. A single answer with twice the thinking allowance solved 18. The same model ran locally on a 16 GB Jetson throughout.

GA1A runs Qwen4-35B-A3B as a private coding assistant on a headless Jetson. It uses the same model weights as stock. We changed how the Jetson generates code and how the assistant handles conflicting instructions.

[Set up the Jetson](SETUP.md) · [Connect Cline](chat/CLINE.md) · [Idle review](#idle-review) · [Browse the results](RESULTS.md) · [Roadmap](ROADMAP.md)

## Coding performance

### Does planning help Qwen4 write correct code?

We asked Qwen4 to describe the steps, identify the rules in the supplied code and give one edge case that might expose a misunderstanding. A second call received the **original request** and the plan as optional notes. No larger model or human clarification was involved.

| First answer on synthetic Python functions | [First 12](quality/decomp45/README.md) | [Harder 8](quality/decomp45/SECOND.md) | [Fresh 12](quality/plan46/README.md) | Total |
| --- | ---: | ---: | ---: | ---: |
| Direct, 512 thinking tokens | 5 | 3 | 6 | 14/32 (43.75%) |
| Direct, 1,024 thinking tokens | 5 | 4 | **9** | 18/32 (56.25%) |
| Separate plan and code, 512 each | **9** | 3 | 8 | **20/32 (62.5%)** |

Planning fixed eight tasks and broke two compared with the shorter direct answer. The gain varied across the three sets. With the same total thinking allowance, splitting the work into two calls gave a smaller, two-task advantage overall. The second call also had the benefit of a written plan.

**The best workflow on the fresh 12 solved 11 after feedback.** We checked each planned answer against five separate examples. When one failed, Qwen4 got the original request, its code and up to two failed examples with expected results. One correction fixed three of four failures. For example, a cache simulation forgot to update the eviction order when an item was read again. The correction fixed that and passed all 84 hidden checks. The path counter still failed.

**Opus 5 Medium solved 12/12 on its first responses** in Claude Project threads on the same fresh tasks. Qwen4’s best first-pass result was 9/12. The comparison covers single functions with caller excerpts. It cannot establish general model parity. One caller allowed two reasonable no-result conventions. Accepting either raises planning alone from 8 to 9 and leaves the 11 and 12 unchanged.

[Try two-pass solving and supervised correction](quality/decomp45/README.md#try-the-two-pass-workflow) · [Protocol, limitations and results](quality/plan46/README.md) · [Paired scores](results/2026-12-14/lab-46/summary.json)

These experiments are opt-in. In ordinary browser chat, **Check task** asks for missing information. The next comparison measures that separate workflow.

### Stock Qwen4 vs GA1A

Each [synthetic Python project](quality/projects39/README.md) contained 16 files. Qwen had to follow imports from one entry point, locate two constants and return both correct file paths and values. Half the projects contained conflicting requirements.

| Same 20 projects | Clear rules | Conflicting rules | Solved | Total time |
| --- | ---: | ---: | ---: | ---: |
| Stock Qwen4 + Short thinking | 10/10 | 5/10 | 15/20 (75%) | 555.26 s |
| GA1A + Short thinking | 10/10 | 5/10 | 15/20 (75%) | **288.79 s** |
| **GA1A + Short thinking + Check task** | **10/10** | **8/10** | **18/20 (90%)** | **512.68 s** |

**Speed with identical inputs.** GA1A matched stock’s solve count in **48% less time**. Generation rose from 15.67 to 32.44 tokens/s. Both used the same IQ1_M weights, 32K context and 512-token thinking budget. Stock ran unmodified llama.cpp. In a [second comparison with all decisions supplied](quality/stock35/README.md), both engines solved 7/12 and GA1A cut the wait from 400 to 160 seconds.

**Accuracy with clarification.** Check task caught eight of ten conflicts. Compared with stock, GA1A gained four solves and lost one. That’s **15 percentage points higher accuracy** and **7.7% less total time**. An optional second review added 235 seconds without solving another project.

The timer included three seconds per simulated user decision. All projects shared one layout. We scored the returned patches without running an editor or applying changes. [Test plan](quality/projects39/PLAN.md) · [Measurements](results/2026-12-13/lab-39/summary.json)

### Why the gains vary

On [12 earlier repairs](quality/clarify31/README.md), adding Check task and scripted replies to GA1A raised solves from **6 to 11**. That’s the **83% relative improvement**. All five gains came from resolving conflicts. Clear tasks stayed at 5/6.

On [12 mixed questions](quality/stock35/README.md) with only three conflicts, stock Qwen4 with thinking and GA1A with thinking and Check task **both solved 6/12**. GA1A took 262 seconds versus 437. It started at five solves, recovered two through clarification and lost one when a malformed check blocked a clear question.

## What made the difference

The biggest coding gains came from **asking for missing rules** and **retrying with evidence of a failure**. Value reflects the benefit we saw for each use case. Each row compares its own test set. The gains overlap and cannot be added together.

| Change | Value | What we measured and how it works |
| --- | --- | --- |
| [Check task](chat/CHECK_TASK.md) | **High** | **5/10 → 8/10** conflicting project edits. Qwen shows its plan and asks for a missing rule. Clear projects stayed at 10/10. |
| [Qwen4 task decomposition](quality/plan46/README.md) | Mixed | **14/32 → 20/32** with a separate plan. On the latest 12 tasks, planning plus a correction triggered by failed examples reached **11/12**. Available as an opt-in lab command. |
| [Targeted repair](quality/IMPROVING.md#two-file-repairs-on-boost) | **High** | **22/52 → 36/52** two-file projects. Retry only the failing function with test feedback and Short thinking. All 22 original successes survived. |
| [Thinking](quality/repairs/README.md) | **High** | **0/12 Off, 3/12 Short, 6/12 Full** on patch selection across three languages. Ten Off answers missed the required format. |
| [Boost](jetson/round16/README.md) | **High for speed** | **43.38 → 49.71 tokens/s** across six development prompts with thinking off. A draft model proposes tokens and Qwen verifies them. |
| [Draft while asking](quality/overlap34/README.md) | **High for waiting time** | **19.49 → 7.40 s** combined wait after four confirmations. Qwen privately starts the likely answer while you decide. Changing direction raised the combined wait from 18.62 to 18.94 s. |
| [Prompt caching](quality/clarify31/README.md#what-did-caching-buy) | **High for long inputs** | **21,517 of 22,092 tokens reused** on one long clarification. Reusing the original input saves a second read. The first read and task check still take time. |
| [Check answer](quality/review27/README.md) | **Medium** | **5/12 → 9/12** repairs with a separate Short review. It added no solves on the 20 projects and broke a correct fix in another trial. |
| [Small inputs](quality/search23/README.md) | **Medium** | **8/12 → 9/12** projects. Comparing 942 extra inputs with trusted results exposed another bug for targeted repair. |
| [Direct decoding](quality/direct25/README.md) | **Low overall** | **17/30 → 19/30** with thinking off, **5/6 → 3/6** with Short. Skipping speculative drafts reached [12/12 vs 10/12](quality/norm23/README.md#direct-decoding-fallback) in a less controlled replay. |
| [Adaptive prompt batching](quality/adaptive29/README.md) | **Low so far** | **3/12 → 4/12** repairs with drafting. Changing how many input tokens Qwen reads at once changed which answers passed. |
| [Layer looping](quality/probe22/README.md#eight-layer-placement) | **Low** | **4/12 → 5/12** for layers 12–19, 16–23 and 20–27 separately. All rescued the same truncated answer. |
| [Idle review](#idle-review) | **Unknown** | **4/4 planted bugs flagged** in a small replay. Qwen revisits questionable answers while the Jetson is idle and suggests corrections. The effect on verified fixes in real projects is still unknown. |

<details>
<summary>More experiments, including mixed results and changes we left off</summary>

| Experiment | Value | Result |
| --- | --- | --- |
| [Speculative decoding](BENCHMARKS.md#first-round--2026-12-12) | High for speed | **15.88 → 32.70 code tokens/s** in an early IQ1_M comparison with a Q8 draft model. Native multi-token prediction reached 30.41. |
| [Reusing unchanged text](BENCHMARKS.md#coding-round-2--2026-12-12) | High for edits | **18.77 → 14.70 s** on two edits. Qwen checked copied spans against the source. Both edits matched the expected syntax trees. |
| [Focused retrieval](RESULTS.md) | High for large inputs | **87.46 → 1.94 s** on one lookup using three files instead of a 28K prompt. [Exact declaration search](index/README.md#exact-declaration-coverage--2026-12-12) found 3/3 missing definitions. |
| [Scoped project memory](memory/RECALL.md) | High for recall | **11 → 0 unrelated notes** across eight synthetic queries. Matching saved fixes to a symbol or module returned all 14 expected notes. |
| [Resident switching](jetson/resident24/README.md) | High for repeated switches | **One load for six replies** moved about 49 seconds of setup and teardown to the session boundaries. |
| [CUDA verification](jetson/five12/README.md#results--12-december-2026) | Medium for speed | **44.51 → 47.30 tokens/s** on one trio and **40.26 → 42.80** on another. Checking four proposed tokens together preserved all 18 answers, including errors. |
| [Quantisation](BENCHMARKS.md#coding-round-2--2026-12-12) | Unknown for quality | **32.31, 33.02 and 31.68 tokens/s** with IQ1_S, IQ1_M and IQ2_XXS respectively. All three missed a slicing check. We still need larger quality comparisons. |
| [Fresh rewrites](quality/repair18/README.md) | Medium | **10/24 → 14/24** after a failed one-line answer. On a [separate set](quality/round19/README.md), allowing a final full function raised 5/16 to 11/16. |
| [Repair budget](quality/budget21/README.md) | Medium | **9/16 → 11/16** on earlier failures when raising the retry budget from 256 to 512 reasoning tokens. Both scored 10/12 on fresh projects. |
| [Selective review](quality/fallback28/README.md) | Medium | **9/12 with six reviews** matched reviewing all 12 in a replay. The same selection rule cost one solve on another set. |
| [Private component reuse](quality/components40/README.md) | Unknown | **3/3 with and without reuse.** Two corrections used a shared helper. [Reusing a rejected draft](quality/shared36/README.md) saved only 5% overall and remains disabled. |
| [Automatic thinking](quality/repairs/README.md) | Low | **6/12 → 4/12** when a rule chose between Full and Short. [Native Low](quality/effort/README.md) sped up three edits but missed a patch format. |
| [Prompt refinement](quality/refinement30/README.md) | Low | **5/12 original, 5/12 rewritten, 4/12 with a checklist.** Both automatic approaches changed requirements. |
| [More visible tests](quality/probe22/README.md#failure-detection-on-boost) | Low | **7/12 either way** with two or four examples per function. Searching for counterexamples helped more. |
| [Output constraints](quality/arrays17/README.md) | Low | **5/16 either way.** Enforcing JSON fixed two formatting errors while the values stayed wrong. [Patch menus](quality/feedback17/README.md) were sensitive to answer order. |
| [Related words](chat/UNSEEN.md) | Low | **4/12 → 3/12** target files in the first four results with broader semantic matching. |
| [Draft depth](quality/accuracy26/README.md) | Low for accuracy | **6, 4, 5 and 4 of 8** at depths one through four. A [one-token cap](quality/accuracy26/CAP.md) tied the default at 5/6 on fresh repairs. |
| [Switching decoding mid-answer](quality/selective28/README.md) | Low | **2/4 → 1/4** when disabling drafting for just the reasoning or final answer. |
| [Repeating layers 12–27](quality/loop20/README.md) | Low | **8/12 → 7/12** with two or three passes. [Three Short repairs](quality/budget21/README.md#can-layer-looping-shorten-a-correction) used 15% fewer estimated non-answer tokens but took 58% longer. |
| [Expert selection](quality/probe22/README.md#expert-selection) | Unknown | **165/704** expert sets changed on the second pass. This shows routing changed. It does not establish a coding gain. |
| [Expert-only recurrence](quality/probe22/README.md#expert-only-recurrence) | Low | **10/12 → 10/12** with a second expert pass and **9/12** with a fitted routing adjustment. |
| [Expert count and calibration](quality/norm23/README.md) | Low | **8/12 with eight, 8/12 with sixteen, 6/12 with calibrated sixteen.** Reducing to four also lost solves on the development set. |
| [Continuous project review](chat/README.md#project-review) | Unknown | Scripted checks verified pause, resume, alerts and rechecking edited files. Live project accuracy remains unmeasured. |

The [results guide](RESULTS.md) covers the remaining runtime, quantisation, GPU kernel, search and coding trials. The [roadmap](ROADMAP.md#next-tests) records what we kept, rejected or deferred.

</details>

### What can survive a change of plan?

In a [Three.js experiment](quality/scene38/README.md), the user changed “a child holding a kite” to “a child holding a light” after three minutes. Keeping all 21 parts of the child cut the wait after the change from **33.75 to 12.98 seconds**. We chose the split by hand. Both versions failed strict formatting checks, and reuse preserved an arm alignment error.

[Automatic component reuse](quality/components40/README.md) now lets GA1A prepare an independent Python helper privately while a question is open. It can recheck that helper after a correction. Two of three corrections received a helper. Both approaches solved all three, so a broader benefit remains unproven. We tested this separately from the 20 projects.

## Idle review

**Last answer · on by default.** After three quiet seconds, Qwen revisits the task, visible warnings and delivered answer. It looks for counterexamples across programming languages, challenges its own predictions and suggests a fix and a regression check. The original Python and JSON checks now supply extra clues.

In a [six-case Jetson replay](quality/review44/README.md), Qwen flagged bugs in **JavaScript, SQL, CSS and TypeScript**. It raised no warnings on the correct Go and Rust answers. These were detection results. One suggested CSS fix still missed fractional screen widths.

- **[Browser](chat/README.md#idle-review)** · Change **Options → Idle review**. Look for the light bulb beside the answer or the **Review** bell at the top.
- **[Cline](chat/CLINE.md#idle-review)** · GA1A’s `/ga1a/v1` bridge reviews completed XML tasks automatically. Open the private review link printed at startup. Use **Copy question for Cline** to follow up, or launch with `--no-idle-review` to disable it.

**Keep checking a project.** Open a Git checkout in [Project Chat](chat/README.md#start-a-session), then select **Review → Review this project while idle**. The **?** beside Review explains both modes. Cline alone does not populate this queue. Leave this optional switch on and keep the helper and Jetson running. Even with the tab closed, Qwen can work through flagged concerns, revisit files shared in subsequent browser answers and check later edits. The bell counts unread results. **Recheck** compares a warning with current code. **Elaborate** explains the evidence. **Propose fix** drafts a request for you to send. You decide which changes to apply in your editor.

New work interrupts review. The [project queue](chat/README.md#project-review) resumes when idle. Switching added up to **3.05 seconds** in our answer review test. Review never executes code or edits files.

## Connect to a headless Jetson

**Open the latest app on your Mac.** [Qwen4.command](Qwen4.command) starts a fresh chat with the browser and helper files from this checkout. Existing tabs keep their own sessions.

**Design tasks.** Browser chat and the GA1A editor use local rules for [design critique, frontend implementation and interface wording](chat/README.md#design-specialists). Start with `/design-critique`, `/frontend` or `/ux-writing` to choose, or `/plain` to skip. Strict HTML entity and CSS declaration requests automatically get a short formatting reminder when recognized. The experimental `/auto-design` command lets Qwen4 choose. In browser chat, enable **Check answer** and **Think while checking** to see a separate review. In a [16-task text comparison](quality/verify49/README.md), model selection matched 13 intended routes versus eight locally. Its first answers passed 10 tests and the separate review answers passed 15. Local first answers passed 11. The review used an extra request. This small test measured instruction following, without rating visual design.

**Close the laptop during a reply.** [Jetson chat over SSH](chat/README.md#jetson-chat-over-ssh) keeps the conversation on the board. Reopening the launcher rejoins the same version. An update opens a separate chat and keeps the previous one available.

Run [Cline in VS Code or a terminal](chat/CLINE.md) on your workstation and keep your project there. The Jetson handles inference. The GA1A endpoint `/ga1a/v1` defaults to Short thinking and Check task with model `qwen4`. Choose `qwen4-off` to disable only answer thinking. We verified a live file read with Cline CLI. The VS Code extension still needs a full test.

[Browser and API access](chat/LAN.md) · [Build instructions](CODING_RUNBOOK.md) · [Privacy](PRIVACY.md) · [License](LICENSE) · [Third-party notices](THIRD_PARTY.md)

## Further improvements

**Bare metal is a longer-term experiment.** The [llm.asm project](https://github.com/alesha-pro/llm.asm) runs Qwen4 directly on an RTX 3090. A Jetson-specific engine could deliver a substantial speedup, but we haven’t measured how much time Linux costs on the Orin. Its integrated GPU and Arm CPU need a different implementation.

I’m [deferring boot experiments](BARE_METAL.md#changes-that-need-an-on-site-fallback) until I can work at the board. They could take several reboots, and I don’t want to rely on Wi-Fi and SSH to recover a machine that might not reconnect. First I’ll profile the current engine, then test with wired access, a local console and a verified recovery path.

## A note from the author

We shipped these improvements in **under 24 hours**. Git records 21 hours and 43 minutes from the first standalone snapshot (`5662c31`) to the [20-project results](quality/projects39/README.md) (`2b0ebfb`).

Thanks to **GPT Astra 6.3** for helping me tune Qwen. I asked Claude to take the benchmark but left it out of development. I wasn’t sure how keen it would be to coach the competition. Astra had no such qualms.
