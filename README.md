# GA1A · Qwen4 on Jetson Orin NX 16 GB

**Stock Qwen4 solved 15 of 20 coding tasks. GA1A solved 18 in about 43 fewer seconds.** Both ran locally on the same 16 GB Jetson with thinking on. GA1A asked for missing requirements and received scripted replies.

GA1A runs Qwen4-35B-A3B as a private coding assistant on a headless Jetson. It uses the same model weights as stock. We changed how the Jetson generates code and how the assistant handles conflicting instructions.

[Set up the Jetson](SETUP.md) · [Connect Cline](chat/CLINE.md) · [Idle review](#idle-review) · [Browse the results](RESULTS.md) · [Roadmap](ROADMAP.md)

## Coding performance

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

| Change | Measured result |
| --- | --- |
| [Check task](chat/CHECK_TASK.md) · high value for ambiguous work | **5/10 → 8/10** on the conflicting project edits. Qwen shows its plan, asks when a decision matters and can draft privately while you decide. |
| [Targeted repairs](quality/IMPROVING.md#two-file-repairs-on-boost) · high value after a failure | **22/52 → 36/52** complete fixes on separate two-file projects. Retrying with a failing example raised total time from 268 to 801 seconds. |
| [Boost](jetson/round16/README.md) · high value for speed | **49.71 generation tokens/s** across six longer development prompts with thinking and Check task off. The 20-project comparison above measures coding with thinking on. |
| [Independent Short review](quality/review27/README.md) · medium value | **5/12 → 9/12** on short repairs. A review also broke a correct solution on an earlier set. Keep the original. |
| [Extra boundary checks](quality/search23/README.md) · medium value | **8/12 → 9/12** after targeted repairs. An extra 942 checks exposed one more bug. |
| [Adaptive prompt batching](quality/adaptive29/README.md) · low value so far | **3/12 → 4/12** with drafting. Direct decoding tied overall and traded one solve for another. |
| [Layer looping](quality/probe22/README.md#eight-layer-placement) · low value so far | **4/12 → 5/12** across three placements. All rescued the same truncated reply and reduced fixes per hour. |

### Working while you decide

On [four coding tasks](quality/overlap34/README.md), starting a private draft while the user considered a question cut the combined wait after confirmation from **19.49 to 7.40 seconds**. When the user chose the other rule, the combined wait rose from 18.62 to 18.94 seconds. All four answers passed either way.

[Prompt caching](quality/clarify31/README.md#what-did-caching-buy) helps when the input is long. GA1A reused **21,517 of 22,092 input tokens** on one long request. The checked answers in the 20-project test reused only 13 tokens each.

### What can survive a change of plan?

In a [Three.js experiment](quality/scene38/README.md), the user changed “a child holding a kite” to “a child holding a light” after three minutes. Keeping all 21 parts of the child cut the wait after the change from **33.75 to 12.98 seconds**. We chose the split by hand. Both versions failed strict formatting checks, and reuse preserved an arm alignment error.

[Automatic component reuse](quality/components40/README.md) now lets GA1A prepare an independent Python helper privately while a question is open. It can recheck that helper after a correction. Two of three corrections received a helper. Both approaches solved all three, so a broader benefit remains unproven. We tested this separately from the 20 projects.

## Idle review

**On by default.** After three quiet seconds, Qwen revisits the task, the answer and any concerns raised along the way. It tries counterexamples, challenges its predictions and suggests targeted corrections across languages. Look for 💡 in [browser chat](chat/README.md#idle-review) or [Cline’s private panel](chat/CLINE.md#idle-review). It never runs the code or changes files.

In a [six-case Jetson replay](quality/review44/README.md), Qwen flagged all four planted bugs in JavaScript, SQL, CSS and TypeScript. It stayed quiet on two correct answers. These were development examples. One proposed CSS fix still missed fractional widths.

A new request cancels the review. Switching took up to **3.05 extra seconds** in our test and can take longer on large inputs. You can ignore alerts. To switch them off, use **Options → Idle review** in the browser or `--no-idle-review` for Cline.

**[Review](chat/README.md#project-review)** in the browser header shows a count of new results. Turn on **Review this project while idle** to revisit shared files as they change, even with the tab closed. Keep the helper running. Recheck one warning or all of them, open **Elaborate** to copy the evidence, or use **Propose fix** to draft a request. This optional queue has been tested with a simulated model.

## Connect to a headless Jetson

Run [Cline in VS Code or a terminal](chat/CLINE.md) on your workstation and keep your project there. The Jetson handles inference. The GA1A endpoint `/ga1a/v1` defaults to Short thinking and Check task with model `qwen4`. Choose `qwen4-off` to disable only answer thinking. We verified a live file read with Cline CLI. The VS Code extension still needs a full test.

[Browser and API access](chat/LAN.md) · [Build instructions](CODING_RUNBOOK.md) · [Privacy](PRIVACY.md) · [License](LICENSE) · [Third-party notices](THIRD_PARTY.md)

## Further improvements

**Bare metal is a longer-term experiment.** The [llm.asm project](https://github.com/alesha-pro/llm.asm) runs Qwen4 directly on an RTX 3090. A Jetson-specific engine could deliver a substantial speedup, but we haven’t measured how much time Linux costs on the Orin. Its integrated GPU and Arm CPU need a different implementation.

I’m [deferring boot experiments](BARE_METAL.md#changes-that-need-an-on-site-fallback) until I can work at the board. They could take several reboots, and I don’t want to rely on Wi-Fi and SSH to recover a machine that might not reconnect. First I’ll profile the current engine, then test with wired access, a local console and a verified recovery path.

## A note from the author

We shipped these improvements in **under 24 hours**. Git records 21 hours and 43 minutes from the first standalone snapshot (`5662c31`) to the [20-project results](quality/projects39/README.md) (`2b0ebfb`).

Thanks to **GPT Astra 6.3** for helping me tune Qwen. I asked Claude to take the benchmark but left it out of development. I wasn’t sure how keen it would be to coach the competition. Astra had no such qualms.
