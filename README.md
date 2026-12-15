# GA1A · Headless Qwen4 on a 16 GB memory budget

**Run a multi-step coding job entirely from the terminal.** The [headless worker](ga1a_worker/README.md) runs independently of the editor and browser. Give it an isolated workspace, the goal and rules, a dependency plan, and checks for each change. Disconnect and return later to inspect progress, review a diff, pause or cancel. Each step gets a fresh context with its approved files. The worker records progress outside the project and checks earlier work again before reporting completion.

**52.53 tokens per second on a 16 GB Jetson Orin NX.** The [boost72 comparison](jetson/speed71/README.md) ran Qwen4-35B-A3B IQ1_M with thinking off and a 32K context. On six long coding tasks generation rose from 49.66 to **52.53 tokens/s** (+5.77%). Including request time, throughput rose from 46.84 to **49.40 tokens/s**. The faster build produced identical answers on all 32 paired tasks. The [original boost profile](jetson/profile.boost) remains available for rollback.

**12 live edits, 20 independent checks.** The [ferry pricing and audio routing jobs](quality/projects69/README.md) each resumed after a worker restart. On [boost72](results/2026-12-16/lab-72/worker/rows.jsonl), Qwen4 updated all 12 JSON files on the first attempt in 52.41 seconds total. All 20 application checks passed. Both plans specified the steps and dependencies.

**Measured headless results.** A [live three-file job](quality/worker68live/README.md) completed in 13.03 seconds across a worker restart. All three edits and the unchanged caller passed independent file checks. Across six longer replacements, generation averaged **37.53 tokens/s**. Python reached 56–58, JSON 34–35 and Markdown 31–32 tokens/s. All six replacements matched the expected files byte for byte. A [40-step test](results/2026-12-15/lab-68/scale.json) with a scripted provider completed 40 dependent edits in 40 calls across three worker processes.

**Recovery and retry controls.** The worker [stopped a repeated edit](quality/stall66/README.md) after one write and [recovered interrupted file changes](quality/recovery67/README.md) without overwriting a concurrent edit. In the [process tests](quality/worker68live/README.md), cancelling a pending generation left the project unchanged.

GA1A runs a private coding assistant on a headless Jetson. For an interactive session, keep your project on your workstation and use [Cline](chat/CLINE.md) to inspect files, approve actions and resume saved tasks. The [browser](chat/README.md) can search a project, ask about conflicting requirements and review answers. The [raw API](#connect-to-a-headless-jetson) gives you direct access to Qwen4.

**When a task outgrows the context window.** [Prepare a fresh context](chat/CLINE.md#prepare-a-fresh-context) with the original goal, confirmed rules, verified progress and current file excerpts. Review the handoff before starting a new Cline task. In a [scripted 25-step test](quality/renew59/README.md), full history filled the window at step 10. Two supervised handoffs let all 25 requests fit and kept a file change made at step 13.

**Coming back tomorrow?** [Save a private checkpoint](#save-and-resume-progress) to keep the goal, confirmed rules, checks, blockers and next step. GA1A checks the Git revision and working tree before resuming. To reopen the conversation itself, [save the Cline task](chat/CLINE.md#save-and-resume-cline-tasks) separately.

**Coordinate changes across modules.** [Save a supervised plan](chat/PROGRESS.md#plan-across-modules) with dependencies, files and required checks. GA1A lists the work you can start, holds back blocked callers and keeps the project open until you record the final application checks. In a [disposable booking project](quality/modules63/README.md), the label helper passed on its own but lost leading zeroes in the full application.

**Read two files together.** In a fresh Cline task, try [`/read-pair`](chat/CLINE.md#read-two-files-together) with two known files. GA1A proposes both reads in one reply. You keep control of file access in Cline. The command skips Check task and goes straight to Qwen4 once Cline returns the results. On [three synthetic lookups](quality/tool_reads/README.md), it used one model call per task instead of three. Both workflows answered all three correctly.

```text
/read-pair src/config.py tests/test_config.py Does the default match the test?
```

**See why a request stopped.** Open the private usage and review link printed by the launcher or call [`GET /ga1a/v1/usage`](chat/CLINE.md#see-what-stopped-a-request). GA1A checks the space needed before each model call. You can see which step ran out of context, hit its answer limit or is waiting for a decision. The [raw endpoint](#connect-to-a-headless-jetson) stays separate.

**Returning to a coding task.** On [three 25,000-token projects](quality/refine56/README.md), keeping the full conversation in cache answered **21/21** questions correctly. Asking Qwen4 to select the relevant history answered **15/21** and displaced the cached prompt. The median time for the side exchange and returns rose from **6.465 to 163.619 seconds**. GA1A keeps the history the client supplies.

**Reasoning tools.** On 12 fresh calculation problems GA1A solved **9 with a bounded tool**, **2 with specialist prompts** and **1 directly**. [Use the calculator from Cline or the API](chat/CLINE.md#standalone-calculations) · [See the tool-selection plan](ROADMAP.md#priority--choosing-and-checking-computational-tools)

## Where do you want to start?

| I want to… | Start here |
| --- | --- |
| Run a job without an editor | [Worker quick start](#run-a-headless-job) · [Plan format and approvals](ga1a_worker/README.md) · [Evidence](quality/worker68live/README.md) |
| Optimise Qwen4 for 16 GB | [Desktop GPU](#using-a-16-gb-desktop-gpu) · [Jetson Orin NX](SETUP.md#rebuilding-on-another-jetson) |
| Select the 52.53 tokens/s build | [Boost72](jetson/speed71/README.md) · [Profile selection](SETUP.md#inference-profiles) |
| Reproduce the earlier 49.71 tokens/s build | [Boost profile](jetson/profile.boost) · [Boost build steps](CODING_RUNBOOK.md#boost-with-four-draft-proposals) · [Benchmark](jetson/round16/README.md#final-matched-repeat) |
| Understand the CUDA optimisations | [Verifying four draft tokens](jetson/five12/README.md) · [Reusing expert weights](dot-experiment/group15/README.md) |
| Run a private local assistant | [Setup](SETUP.md) · [Browser chat](chat/README.md) · [Direct API](#connect-to-a-headless-jetson) |
| Connect VS Code or the terminal | [Cline setup](chat/CLINE.md) · [Read one file with Claude Code](chat/CLAUDE_CODE.md) |
| Continue a long task | [Save progress](#save-and-resume-progress) · [Check the context budget](chat/CLINE.md#check-context-before-a-long-request) · [Prepare a handoff](chat/CLINE.md#prepare-a-fresh-context) |
| Improve coding and reasoning | [Thinking budgets](chat/README.md#thinking) · [Harness experiments](#what-made-the-difference) · [Verified fixes per hour](quality/IMPROVING.md) |
| Check the evidence | [Results](RESULTS.md) · [Standard benchmarks](quality/STANDARD_BENCHMARKS.md) · [Opus 5 comparison](#opus-5-comparison) |
| Follow development | [Roadmap](ROADMAP.md#harness-priorities) · [Long-running tasks](LONG_TASKS.md) |

## Run a headless job

Use Python 3.10 or later from the repository root on the host with the project. Run Qwen4 locally or use the [SSH tunnel](SETUP.md#one-computer-over-ssh) to the Jetson. The worker uses the raw model server on loopback port 8094. Leave the worker process and tunnel running while disconnected. No system service is installed.

The [worker guide](ga1a_worker/README.md) shows how to prepare a plan. Choose a dedicated working copy and a private state directory outside Git on the same filesystem. In a persistent terminal on that host, start the queue processor.

```sh
python3 -B -m ga1a_worker --state "$HOME/.local/share/qwen4/worker" serve --port 8094
```

From a second terminal on the same host, submit a reviewed plan and use the returned job ID to inspect it.

```sh
python3 -B -m ga1a_worker --state "$HOME/.local/share/qwen4/worker" submit --workspace "$WORKSPACE" --allow-read < "$PLAN"
python3 -B -m ga1a_worker --state "$HOME/.local/share/qwen4/worker" status "$JOB"
python3 -B -m ga1a_worker --state "$HOME/.local/share/qwen4/worker" diff "$JOB"
```

By default each write waits for approval. Inspect the proposed diff and use `approve "$JOB" "$DIGEST"` with the same command prefix. Approval includes rollback on a failed check. Add `--allow-edits` at submission only when you authorise edits and rollback for that plan. [Bounded retries](quality/stall66/README.md) stop repeated failures. [Recovery](quality/recovery67/README.md) checks the actual files before resuming an interrupted edit. A conflict requires inspection.

Use one existing text file per step. Keep each request small enough for the active slot and the whole selected working set within 16 MiB. Larger repositories can stay on disk. Checks cover expected text, hashes, JSON, substrings and Python syntax. The worker cannot execute model-generated commands. Run the project's own tests and review the diff before accepting the result. [Protect private job records](PRIVACY.md).

## Using a 16 GB desktop GPU

With 16 GB of dedicated VRAM, you can use the host’s separate RAM for parts of the model. We’ve benchmarked GA1A on the Jetson only. On a desktop, measure how much fits on the GPU and how fast it runs with your chosen context length.

1. **Start with stock inference.** Follow [Unsloth’s Qwen4 guide for llama.cpp](https://unsloth.ai/docs/models/qwen4#run-qwen4-in-llama-cpp). Choose a quantisation and context length that leave room for the cache and work buffers. Our [IQ1_M setup](QUALITY_AND_SSD.md) uses a 10.83 GB main file and a separate 11.52 GB lookup table mapped from SSD. File sizes alone don’t tell you how much VRAM you need.
2. **Try the harness ideas on your own server.** Compare a direct answer with one using [focused source excerpts](project_context/README.md), [a clarification](chat/CHECK_TASK.md) or [feedback from a failing test](quality/plan46/README.md). These experiments need no custom CUDA code. Check your server’s chat template and thinking settings first.
3. **Profile before porting CUDA code.** The [boost build](CODING_RUNBOOK.md#boost-with-four-draft-proposals) targets the Orin’s SM87 GPU. Rebuild for your GPU and [check the tensor formats and kernel behaviour](portability/README.md#what-to-keep-and-what-to-check). Compare with stock on identical prompts and check correctness as well as speed.

## Built to carry forward

[Model independence is a project goal](portability/HARNESSES.md). Keep the calculator, planning, verification, execution feedback and context selection reusable. The upgrade runner replays the same questions with direct answers, specialist guidance, planning and review. It measures whether the next model gets more benefit from each workflow. A stronger model could make planning or self-correction more effective. That remains a hypothesis until we compare both models.

## What made the difference

We first tuned how fast Qwen4 generates tokens, then measured how often it solves the task. Each row uses a different test. To inspect the original speed milestone in a clone, run `git show --stat a651f40`.

| Milestone | What we measured on the Orin NX |
| --- | --- |
| **Generation speed** `a651f40` | The [boost build](jetson/round16/README.md#final-matched-repeat) raised generation from **43.38 to 49.71 tokens/s** compared with T7. The two groups of three prompts reached 51.37 and 47.83. Sustained 50 on fresh work remains a target. Two separate short prompts hit their output caps on both builds. |
| **Thinking** `169efbc` | On [12 patch-selection tasks](quality/repairs/README.md), Off solved **0/12**, Short **3/12** and Full **6/12**. Ten Off replies failed the required format. |
| **Clarification** `2b0ebfb` | On [20 project edits](#stock-qwen4-vs-ga1a), GA1A solved **15/20** directly and **18/20** with Check task and scripted user decisions. Four projects improved and one regressed, all with conflicting requirements. |
| **Test feedback** | On [52 two-file repairs](quality/IMPROVING.md#two-file-repairs-on-boost), examples of failures and 28 targeted retries raised complete fixes from **22 to 36**. Model and grading time rose from 268 to 801 seconds. |
| **Switching conversations** | When a side task displaced the original cache, [restoring a snapshot](quality/snapshot52/README.md) cut the median interruption from **72.62 to 5.44 seconds** compared with reading 25,000 tokens again. In the [follow-up](quality/switch55/README.md), both tasks fit together and preserving the cached transcript beat taking snapshots. The trial used one checkpoint per slot after the first run hit the memory guard. Normal server settings are unchanged. |
| **Task wording** | On [nine configuration repairs](quality/refine56/README.md), the original solved one, a rewrite solved none and the original plus notes solved two. Notes cost more time per verified repair. Raising the solver limit from 64 to 384 tokens reduced cutoffs without adding a solve. GA1A keeps the original request. |
| **Planning** | On [32 functions](#does-planning-help-qwen4-write-correct-code), a separate plan solved **20** versus **14** with Short or **18** with longer thinking. On [16 new functions](quality/adaptive47/README.md), planning solved **7** and the longer direct answer solved **12**. Planning remains optional. |
| **Formatting** | For [14 exact HTML and CSS snippets](#design-specialists), a short formatting reminder improved **6/14 to 13/14**. All four gains on the final six came from removing unwanted formatting. Visual quality remains untested. |

## Try a context handoff

With the [local editor bridge](chat/CLINE.md#connect-from-vs-code) running and its temporary key in `GA1A_KEY`, run this synthetic example from the repository root.

```sh
python3 -B -m chat.handoff <<'JSON'
{
  "goal": "Compare parcel labels.",
  "rules": ["Keep the prefix \"LOT-\"."],
  "verified": "Checked the format.",
  "blockers": "None",
  "next_step": "Report the value.",
  "current": {"label.txt": "LOT-omega"},
  "pending": false
}
JSON
```

The command checks space for a text request and prints the proposed opening message. You supply the current excerpts and decide whether to paste it into a fresh task. Cline adds its own instructions, so the bridge checks the complete request again. [API clients](quality/renew59/README.md) can also refresh approved reads and prepare a handoff as the window fills.

## Save and resume progress

Use a [private task checkpoint](chat/PROGRESS.md) between steps on a Git project. From the GA1A repository root, set `PROJECT` to the project’s root directory. This synthetic example saves one reviewed step. It works offline.

```sh
python3 -B -m chat.progress save parcel --project "${PROJECT:?Set PROJECT to the project root}" <<'JSON'
{
  "goal": "Check the parcel format.",
  "rules": ["Keep the LOT- prefix."],
  "verified": "Checked the parser.",
  "blockers": "Missing integration test.",
  "next_step": "Check the caller.",
  "pending": false
}
JSON
python3 -B -m chat.progress resume parcel --project "${PROJECT:?Set PROJECT to the project root}"
```

`resume` returns the last complete record for review. It never runs the next step. GA1A checks for edits again at the end of the scan and rereads approved sources. Keep edits paused while you use the result. If the checkout changed, use `show` to inspect the saved state and review the differences before replacing it. Records are **unencrypted** and stored outside Git on this computer. Keep real task details out of shell history and follow the [storage and cleanup guide](chat/PROGRESS.md).

In the [restart test](quality/progress60/README.md), GA1A recovered the previous checkpoint after the writer stopped just before replacing it. A second clone of the same commit could not access the saved task. For [multi-module work](LONG_TASKS.md#4-break-the-goal-into-verifiable-steps), identify dependencies and review which earlier checks each edit invalidates. Use [`chat.handoff --cline`](chat/CLINE.md#preserve-multiline-handoffs) to preserve indentation in a new Cline CLI task.

## Connect to a headless Jetson

**New board?** Start with the [rebuild guide](SETUP.md#rebuilding-on-another-jetson). The repository includes source, build instructions, checksums and measurements. Obtain the model and draft weights separately. The tested configuration uses one 32,768-token slot, [pinned llama.cpp and custom SM87 libraries](CODING_RUNBOOK.md) with a Q8 DFlash2 draft model. A clean rebuild on a second board remains unverified.

| With a working Jetson | How to start |
| --- | --- |
| VS Code or terminal | Connect [Cline](chat/CLINE.md) to `/ga1a/v1` with model `qwen4`. Ordinary editor tasks use Check task, Short and a 3,072-token answer limit. `qwen4-off` turns off answer thinking. A live Cline CLI read passed. Full VS Code testing is pending. |
| Direct model access | Open the [SSH tunnel](SETUP.md#one-computer-over-ssh) and use `/v1` with model `qwen4`. This bypasses the GA1A workflows. Raw thinking defaults off. |
| GA1A API | [Start the editor bridge](chat/CLINE.md#connect-from-vs-code) and send text requests to `/ga1a/v1/chat/completions`. Use `/calculate` at the beginning of a standalone calculation. Check the returned inputs and operation. |
| Read-only second client | [Claude Code with local Qwen4](chat/CLAUDE_CODE.md) supports a single approved file and follow-ups. It uses native Messages without the GA1A editor harness. |
| Browser | Open [Qwen4.command](Qwen4.command) on a configured Mac for a new session, or use the optional [HTTPS gateway](chat/LAN.md). [Jetson Chat.command](Jetson%20Chat.command) keeps processing a submitted request when the laptop disconnects. |

With the [SSH tunnel](SETUP.md#one-computer-over-ssh) open and Cline CLI 2.14.0 installed, run these commands from the project you want to work on. Replace the checkout path and choose a new save name.

```sh
python3 -B /path/to/Qwen4/chat/cline_session.py --save invoices
# After a clean exit, come back to the same project directory.
python3 -B /path/to/Qwen4/chat/cline_session.py --resume invoices
```

Named task history includes messages and source excerpts. It stays **unencrypted on this computer** outside the checkout. Each launch gets a new key and requires tool approvals. Omit both options for temporary history. Resuming a task does not increase its context limit.

**What survives a restart?** In a [live file-read test](quality/client54/README.md), Cline answered from saved file contents after a 653-second break. An earlier immediate resume hit the lab’s memory check. In a [separate two-file test](quality/cline55/README.md) with scripted replies, Cline CLI 2.14.0 kept all six answers in its local history but omitted earlier answer markers from the five resumed API requests. One request still contained outdated file contents.

When [returning to a task](chat/CLINE.md#returning-to-a-task), restate decisions that matter and recheck files that may have changed. Use a separate task for unrelated work. The [Claude Code launcher](quality/clients53/README.md) also passed a read and follow-up on one approved file. Multi-file editing across restarts remains unverified.

**Browser defaults.** [Check task](chat/CHECK_TASK.md) looks for missing decisions before answering. [Thinking](chat/README.md#thinking) starts at Short (512 tokens). Choose Full (1,536) for more reasoning. The [reply limit](chat/README.md#keeping-it-fast) is up to 16,384 tokens including thinking, subject to remaining context. [Idle review](#idle-review) starts after three quiet seconds. **Check answer** is a separate optional request.

**Project context.** [Focused search](chat/README.md#choosing-context) selects excerpts for the question. In one [synthetic lookup](results/2026-12-12/lab-06/search.jsonl), three files gave the answer in 1.94 seconds versus 87.46 seconds with the whole 28K input. [Local folders](chat/README.md#local-folders) let you choose files in the browser. [Approved notes](memory/README.md) carry project decisions across chats. Review the [privacy boundaries](PRIVACY.md) before sharing code.

## Reasoning specialists

[Automatic and manual selection](chat/README.md#reasoning-specialists) works in browser chat and the GA1A editor endpoint. Exact text and optimisation can trigger full guidance. Functions described in prose can trigger a short delivery reminder. Use `/math`, `/algorithm`, `/exact-text` or `/constraints` for the full checks and `/plain` to skip them.

Try `/calculate` in [browser chat](chat/README.md#calculator), or choose **Preview** on a standalone question to see whether GA1A suggests the calculator. It shows the selected operation, inputs and result so you can check the interpretation. A [command-line version](quality/calculation51/README.md) is also available.

The calculator delivered the largest gain in the [reasoning experiments](quality/loop51/README.md). On 12 fresh synthetic problems Qwen4 answered **1/12** directly and **2/12** with specialist instructions. When asked to specify a calculation for a bounded tool, it solved **9/12**. Three calls were invalid. The calculator is opt-in and never executes model-written code.

## Design specialists

Browser chat and the GA1A editor use local rules automatically. To choose a workflow yourself, start the request with a command.

| Command | Example request |
| --- | --- |
| `/design-critique` | Review the empty state below the product list. Can someone tell which records are missing? |
| `/ux-writing` | Rewrite the message so it distinguishes unverified activity from no products. |
| `/frontend` | Put the message inside the activity panel and keep both links keyboard accessible. |
| `/plain` | Skip specialist instructions for this request. |
| `/auto-design` | Let Qwen4 choose. Two votes with reversed menu order must agree or the request stays general. |

A task command overrides an [editor default](chat/CLINE.md#how-decisions-work) set by a command alone on the first nonblank line of the initial system message. The [specialist guide](chat/README.md#design-specialists) explains mixed requests, exact snippets and the default local rules.

**Choosing a workflow and getting the answer right are different tests.** On [16 constrained requests](quality/verify49/README.md), Qwen4 identified 13 intended routes versus eight locally. First answers passed 10/16 versus 11/16 locally. An extra Short review of the model-routed answers scored **15/16** on the second replies alone. It corrected two content errors and three formatting errors. On [six separate live requests](quality/verify49/README.md#live-delivery), local routing passed five, model routing passed four and one local review lost a correct answer. Model routing stays opt-in.

To see both replies, turn on **Check answer** and **Think while checking**. The original stays available. Recognized exact HTML entity and CSS declaration requests automatically get a brief output reminder instead of full frontend guidance. On the [last six snippets](quality/verify49/README.md#html-and-css-controls), it took the score from 2/6 to 6/6 without another model call.

## Coding performance

### Does higher precision help Qwen4 write code?

We asked each model to **write a complete Python function** for the same 12 new two-file projects. It saw the caller, requirements and one worked example. We checked the answers in a restricted sandbox against 2,921 hidden helper cases and 976 hidden caller cases. No retries. Both ran on the 16 GB Jetson at 8K with the same 512-token thinking allowance.

| [First attempts](quality/repair62/README.md) | IQ1_M | IQ2_XXS |
| --- | ---: | ---: |
| Original grader | 8/12 | 10/12 |
| Same answers with `str.islower()` allowed | **10/12** | **10/12** |
| Generation tokens/s | 38.54 | 33.37 |
| Total request time | 216 s | 229 s |
| Minimum available RAM | 2,890 MiB | 1,854 MiB |

**IQ1_M remains the 32K default.** Two of its functions used a standard string method that the original grader blocked. In a separate check allowing that method, both passed unmodified. The models solved eight projects in common and two different ones each. Twelve projects cannot settle a small accuracy difference. The [earlier choice test](quality/variants61/README.md) measured a different skill. Its [formatting follow-up](quality/repair62/README.md#did-the-earlier-choice-test-reject-good-answers) now distinguishes wrapped answers from ambiguous replies.

**The existing CUDA work carries over.** On [three matched IQ2_XXS timing prompts](quality/repair62/README.md#how-much-does-the-tuned-cuda-library-help-iq2_xxs), swapping only the stock CUDA library for GA1A’s tuned one raised generation from **25.99 to 33.79 tokens/s** with identical output hashes. This 30% gain was already present in the earlier boost configuration. Dropping from four draft proposals to three slowed generation and changed two answers.

### Does planning help Qwen4 write correct code?

We asked Qwen4 to describe the steps, identify the rules in the supplied code and give one edge case that might expose a misunderstanding. A second call received the **original request** and the plan as optional notes. No larger model or human clarification was involved.

| First answer on synthetic Python functions | [First 12](quality/decomp45/README.md) | [Harder 8](quality/decomp45/SECOND.md) | [Fresh 12](quality/plan46/README.md) | Total |
| --- | ---: | ---: | ---: | ---: |
| Direct, 512 thinking tokens | 5 | 3 | 6 | 14/32 (43.75%) |
| Direct, 1,024 thinking tokens | 5 | 4 | **9** | 18/32 (56.25%) |
| Separate plan and code, 512 each | **9** | 3 | 8 | **20/32 (62.5%)** |

Planning fixed eight tasks and broke two compared with the shorter direct answer, a net gain of **18.75 percentage points**. Against a single call with the same total thinking allowance, the gain was **6.25 points**. The second call could also read the written plan.

**On the fresh 12, planning plus test feedback solved 11.** We checked each planned answer against five separate examples. When one failed, Qwen4 got the original request, its code and up to two failed examples with expected results. One correction fixed three of four failures. For example, a cache simulation forgot to update the eviction order when an item was read again. The correction fixed that and passed all 84 hidden checks. The path counter still failed.

One caller allowed two reasonable no-result conventions. Accepting either would raise planning alone from 8 to 9 and leave the 11 solves after feedback unchanged.

[Try two-pass solving and supervised correction](quality/decomp45/README.md#try-the-two-pass-workflow) · [Protocol, limitations and results](quality/plan46/README.md) · [Paired scores](results/2026-12-14/lab-46/summary.json)

**The next test reversed the result.** On [16 new coding tasks](quality/adaptive47/README.md), one 1,024-token thinking budget solved 12. Planning and letting Qwen4 choose between direct and planned each solved seven. Only the first-answer comparison finished. The correction study stopped partway through.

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

The timer included three seconds per simulated user decision. Only Check task received the scripted decisions. That workflow used an earlier planner. All projects shared one layout. We scored the returned patches without running an editor or applying changes. [Test plan](quality/projects39/PLAN.md) · [Measurements](results/2026-12-13/lab-39/summary.json)

### Why the gains vary

On [12 earlier repairs](quality/clarify31/README.md), adding Check task and scripted replies to GA1A raised solves from **6 to 11**. All five gains came from resolving conflicts. Clear tasks stayed at 5/6.

On [12 mixed questions](quality/stock35/README.md) with only three conflicts, stock Qwen4 with thinking and GA1A with thinking and Check task **both solved 6/12**. GA1A took 262 seconds versus 437. It started at five solves, recovered two through clarification and lost one when a malformed check blocked a clear question.

## Opus 5 comparison

| First answers on the same tasks | GA1A | Opus 5 Medium |
| --- | --- | --- |
| [10 selected HumanEval tasks with local checks](quality/comparison32/README.md) | 8/10 Short, also 8/10 when scoring code alone | 7/10 as delivered, 9/10 when scoring code alone |
| [12 Python functions](quality/plan46/README.md) | 9/12 direct with 1,024 thinking tokens, 8/12 with a plan | 12/12 |
| [16 coding and eight reasoning questions](quality/adaptive47/README.md) | 14/24 direct with 1,280 thinking tokens, 8/24 with adaptive selection | 24/24 |
| [Five selected reasoning challenges](quality/replay50/README.md) | 0/5 with Full thinking on both local and `/auto-design` routes | 4/5 |
| [Same five, Round 51](quality/loop51/README.md#calculations-and-the-opus-replay) | 0/5 direct, automatic or full specialist. **4/5 with the calculator** | 4/5 from the original run |

On the tool-assisted replay GA1A solved the repeated-letter task and missed conditional probability. Opus got those two the other way round. We knew the problem types when designing the tools. These are regression tests.

The five-question search stopped at the first Opus error. In Round 50, both GA1A routes kept every question general. The optional route gave **6/9** for a probability of **2/3**, missing the instruction to reduce the fraction. No review recovered an exact pass. Both models missed the repeated-letter counts.

Claude Project and the Jetson used different runtimes and budgets. Keep first answers separate from the 11/12 after test feedback. These small studies do not establish a general intelligence ranking.

## Standard benchmarks

[Round 32](quality/public32/README.md) used 12 selected HumanEval functions with extra Python restrictions and 17,806 local checks. Short and Check task each solved 10/12. Reviewing six preselected answers increased the total to 11/12. These figures describe the local test only.

[Round 51](quality/loop51/README.md) tested six workflows per suite on fixed samples. The Python screens use local checks in isolated WebAssembly guests. These are development results. Full benchmark scores are pending.

| Sample | Direct | Best strict result | What held up |
| --- | ---: | ---: | --- |
| HumanEval+ | 14/30 | 26/30 | The short prompt lost a working function on confirmation. Keep supplied signatures direct. |
| MBPP+ | 6/30 | 21/30 | Better delivery. Both produced 21 working functions when code fences were ignored. Strict confirmation improved from 1/10 to 6/10. |
| GSM8K | 49/50 | 49/50 | Direct won. |
| IFEval | 33/40 | 37/40 | Fresh confirmation fell from 7/10 to 6/10. Keep the full checklist optional. |

[Prepare the standard suites](quality/STANDARD_BENCHMARKS.md) · [Run the headless evaluation](quality/loop51/README.md#before-running) · [Repeat after an upgrade](portability/HARNESSES.md)

<details>
<summary>Earlier experiments and tradeoffs</summary>

Each study lists its own test conditions and limits.

| Change | What we measured and how it works |
| --- | --- |
| [Thinking](quality/repairs/README.md) | **0/12 Off, 3/12 Short, 6/12 Full** on patch selection across three languages. Ten Off answers missed the required format. |
| [Draft while asking](quality/overlap34/README.md) | **19.49 → 7.40 s** combined wait after four confirmations. Qwen privately starts the likely answer while you decide. Changing direction raised the combined wait from 18.62 to 18.94 s. |
| [Prompt caching](quality/clarify31/README.md#what-did-caching-buy) | **21,517 of 22,092 tokens reused** on one long clarification. Reusing the original input saves a second read. The first read and task check still take time. |
| [Check answer](quality/review27/README.md) | **5/12 → 9/12** repairs with a separate Short review. It added no solves on the 20 projects and broke a correct fix in another trial. |
| [Small inputs](quality/search23/README.md) | **8/12 → 9/12** projects. Comparing 942 extra inputs with trusted results exposed another bug for targeted repair. |
| [Direct decoding](quality/direct25/README.md) | **17/30 → 19/30** with thinking off, **5/6 → 3/6** with Short. Skipping speculative drafts reached [12/12 vs 10/12](quality/norm23/README.md#direct-decoding-fallback) in a less controlled replay. |
| [Adaptive prompt batching](quality/adaptive29/README.md) | **3/12 → 4/12** repairs with drafting. Changing how many input tokens Qwen reads at once changed which answers passed. |
| [Layer looping](quality/probe22/README.md#eight-layer-placement) | **4/12 → 5/12** for layers 12–19, 16–23 and 20–27 separately. All rescued the same truncated answer. |
| [Speculative decoding](BENCHMARKS.md#first-round--2026-12-12) | **15.88 → 32.70 code tokens/s** in an early IQ1_M comparison with a Q8 draft model. Native multi-token prediction reached 30.41. |
| [Reusing unchanged text](BENCHMARKS.md#coding-round-2--2026-12-12) | **18.77 → 14.70 s** on two edits. Qwen checked copied spans against the source. Both edits matched the expected syntax trees. |
| [Focused retrieval](RESULTS.md) | **87.46 → 1.94 s** on one lookup using three files instead of a 28K prompt. [Exact declaration search](index/README.md#exact-declaration-coverage--2026-12-12) found 3/3 missing definitions. |
| [Scoped project memory](memory/RECALL.md) | **11 → 0 unrelated notes** across eight synthetic queries. Matching saved fixes to a symbol or module returned all 14 expected notes. |
| [Resident switching](jetson/resident24/README.md) | **One load for six replies** moved about 49 seconds of setup and teardown to the session boundaries. |
| [CUDA verification](jetson/five12/README.md#results--12-december-2026) | **44.51 → 47.30 tokens/s** on one trio and **40.26 → 42.80** on another. Checking four proposed tokens together preserved all 18 answers, including errors. |
| [Quantisation](BENCHMARKS.md#coding-round-2--2026-12-12) | **32.31, 33.02 and 31.68 tokens/s** with IQ1_S, IQ1_M and IQ2_XXS respectively. All three missed a slicing check. We still need larger quality comparisons. |
| [Fresh rewrites](quality/repair18/README.md) | **10/24 → 14/24** after a failed one-line answer. On a [separate set](quality/round19/README.md), allowing a final full function raised 5/16 to 11/16. |
| [Repair budget](quality/budget21/README.md) | **9/16 → 11/16** on earlier failures when raising the retry budget from 256 to 512 reasoning tokens. Both scored 10/12 on fresh projects. |
| [Selective review](quality/fallback28/README.md) | **9/12 with six reviews** matched reviewing all 12 in a replay. The same selection rule cost one solve on another set. |
| [Private component reuse](quality/components40/README.md) | **3/3 with and without reuse.** Two corrections used a shared helper. [Reusing a rejected draft](quality/shared36/README.md) saved only 5% overall and remains disabled. |
| [Automatic thinking](quality/repairs/README.md) | **6/12 → 4/12** when a rule chose between Full and Short. [Native Low](quality/effort/README.md) sped up three edits but missed a patch format. |
| [Prompt refinement](quality/refinement30/README.md) | **5/12 original, 5/12 rewritten, 4/12 with a checklist.** Both automatic approaches changed requirements. |
| [More visible tests](quality/probe22/README.md#failure-detection-on-boost) | **7/12 either way** with two or four examples per function. Searching for counterexamples helped more. |
| [Output constraints](quality/arrays17/README.md) | **5/16 either way.** Enforcing JSON fixed two formatting errors while the values stayed wrong. [Patch menus](quality/feedback17/README.md) were sensitive to answer order. |
| [Related words](chat/UNSEEN.md) | **4/12 → 3/12** target files in the first four results with broader semantic matching. |
| [Draft depth](quality/accuracy26/README.md) | **6, 4, 5 and 4 of 8** at depths one through four. A [one-token cap](quality/accuracy26/CAP.md) tied the default at 5/6 on fresh repairs. |
| [Switching decoding mid-answer](quality/selective28/README.md) | **2/4 → 1/4** when disabling drafting for just the reasoning or final answer. |
| [Repeating layers 12–27](quality/loop20/README.md) | **8/12 → 7/12** with two or three passes. [Three Short repairs](quality/budget21/README.md#can-layer-looping-shorten-a-correction) used 15% fewer estimated non-answer tokens but took 58% longer. |
| [Expert selection](quality/probe22/README.md#expert-selection) | **165/704** expert sets changed on the second pass. This shows routing changed. It does not establish a coding gain. |
| [Expert-only recurrence](quality/probe22/README.md#expert-only-recurrence) | **10/12 → 10/12** with a second expert pass and **9/12** with a fitted routing adjustment. |
| [Expert count and calibration](quality/norm23/README.md) | **8/12 with eight, 8/12 with sixteen, 6/12 with calibrated sixteen.** Reducing to four also lost solves on the development set. |
| [Continuous project review](chat/README.md#project-review) | Scripted checks verified pause, resume, alerts and rechecking edited files. Live project accuracy remains unmeasured. |

The [results guide](RESULTS.md) covers the remaining runtime, quantisation, GPU kernel, search and coding trials. The [roadmap](ROADMAP.md#next-tests) records what we kept, rejected or deferred.

</details>

## What can survive a change of plan?

In a [Three.js experiment](quality/scene38/README.md), the user changed “a child holding a kite” to “a child holding a light” after three minutes. Keeping all 21 parts of the child cut the wait after the change from **33.75 to 12.98 seconds**. We chose the split by hand. Both versions failed strict formatting checks, and reuse preserved an arm alignment error.

[Automatic component reuse](quality/components40/README.md) now lets GA1A prepare an independent Python helper privately while a question is open. It can recheck that helper after a correction. Two of three corrections received a helper. Both approaches solved all three, so a broader benefit remains unproven. We tested this separately from the 20 projects.

## Idle review

**Last answer · on by default.** After three quiet seconds, Qwen revisits the task, visible warnings and delivered answer. It looks for counterexamples across programming languages, challenges its own predictions and suggests a fix and a regression check. The original Python and JSON checks now supply extra clues.

In a [six-case Jetson replay](quality/review44/README.md), Qwen flagged bugs in **JavaScript, SQL, CSS and TypeScript**. It raised no warnings on the correct Go and Rust answers. These were detection results. One suggested CSS fix still missed fractional screen widths.

- **[Browser](chat/README.md#idle-review)** · Change **Options → Idle review**. Look for the light bulb beside the answer or the **Review** bell at the top.
- **[Cline](chat/CLINE.md#idle-review)** · GA1A’s `/ga1a/v1` bridge reviews completed XML tasks automatically. Open the private review link printed at startup. Use **Copy question for Cline** to follow up, or launch with `--no-idle-review` to disable it.

**Keep checking a project.** Open a Git checkout in [Project Chat](chat/README.md#start-a-session), then select **Review → Review this project while idle**. The **?** beside Review explains both modes. Cline alone does not populate this queue. Leave this optional switch on and keep the helper and Jetson running. Even with the tab closed, Qwen can work through flagged concerns, revisit files shared in subsequent browser answers and check later edits. The bell counts unread results. **Recheck** compares a warning with current code. **Elaborate** explains the evidence. **Propose fix** drafts a request for you to send. You decide which changes to apply in your editor.

New work interrupts review. The [project queue](chat/README.md#project-review) resumes when idle. Switching added up to **3.05 seconds** in our answer review test. Review never executes code or edits files.

[Browser and API access](chat/LAN.md) · [Build instructions](CODING_RUNBOOK.md) · [Privacy](PRIVACY.md) · [License](LICENSE) · [Third-party notices](THIRD_PARTY.md)

## A note from the author

Thanks to **GPT Astra 6.3** for helping me tune Qwen. I asked Claude to take the benchmark but left it out of development. I wasn’t sure how keen it would be to coach the competition. Astra had no such qualms.
