# Qwen4 on Jetson Orin NX 16 GB · GA1A

Run **Qwen4-35B-A3B** privately on a headless Jetson from a browser, coding editor or API client. Connect from Windows, Linux, macOS, a phone or a tablet. Inference runs on the board.

**[Stock Qwen4 vs GA1A](#stock-qwen4-vs-ga1a)** · On 20 synthetic projects with 16 files each, **stock Qwen4 with thinking solved 15/20 in 555 s**. **GA1A with thinking and Check task solved 18/20 in 513 s**. Half needed a user decision. With all requirements clear, both scored 10/10.

**Biggest coding wins** · [Check task](chat/CHECK_TASK.md) plus user clarification raised **6/12 → 11/12** repairs when half the tasks had conflicting requirements. On [52 separate projects](quality/IMPROVING.md#two-file-repairs-on-boost), targeted Short retries raised **22/52 → 36/52**. [What made the difference](#what-made-the-difference)

**Engine throughput** · [49.71 generation tokens/s](#how-fast-is-it-in-everyday-use) across six longer coding requests with thinking and Check task off. **46.91 tokens/s** including request overhead · **48K** optional context.

[Set up the board](SETUP.md#rebuilding-on-another-jetson) · [Browser and API](chat/LAN.md) · [Cline](chat/CLINE.md) · [Coding performance](#coding-performance) · [Coding quality](quality/IMPROVING.md) · [Measurements](RESULTS.md) · [Roadmap](ROADMAP.md)

GA1A is an independent build for one user and one inference slot. It includes CUDA source, build scripts, a browser helper and the benchmark history. **Starting from a new Jetson?** The [build runbook](CODING_RUNBOOK.md) requires separate model downloads and a pinned llama.cpp build. We tested the existing deployment. A clean rebuild on a second board remains unverified.

## Connect to an installed Jetson

| Where you work | Start here | Who selects the files? |
| --- | --- | --- |
| Browser on a desktop, tablet or phone | Open the [private HTTPS link](chat/LAN.md#open-the-browser-link). | Paste text, or enable [Project Chat](chat/README.md) to preview excerpts from a checkout on the gateway host. |
| VS Code with Cline | Use [GA1A for Cline](chat/CLINE.md) with `/ga1a/v1`, model `qwen4`, 32K context and XML tools. The [terminal launcher](chat/CLINE.md#isolated-cline-cli) configures both Plan and Act. | Cline reads the workstation checkout. Review its file changes and commands. |
| Continue or your own client | Use [OpenAI Chat Completions](chat/LAN.md#coding-clients) at `https://<host>:8443/v1`. | Your client supplies context and manages permissions. |
| Terminal agent | See [Responses and Anthropic Messages examples](chat/LAN.md#editor-and-terminal-examples). | Your agent manages the project and conversation. |

**One workstation** — Open the [SSH tunnel](SETUP.md#one-computer-over-ssh). In a second terminal run `python3 -B chat/editor.py` here. Use the printed key at `http://127.0.0.1:8095/ga1a/v1` for **Short thinking, Check task and private drafting**. Choose `qwen4-off` to disable only answer thinking. The original raw API stays at `http://127.0.0.1:8094/v1`.

**Several devices on a trusted LAN** — With Python 3.10+ and Caddy on the Jetson, run the following in Bash from this source checkout, separate from the installed `~/qwen4` runtime. Select the board’s private IPv4 address from the list.

```bash
~/qwen4/qwen4 start
ip -4 -brief address
read -r -p "Private IPv4 address: " LAN_IP
python3 -B chat/lan.py "$LAN_IP"
```

Follow the [certificate instructions](chat/LAN.md#open-the-browser-link) before connecting. The launcher prints a **private browser link** and a separate **API key**. Anyone with the link can access the shared conversation and any enabled project. Keep both credentials private. Control-C ends gateway access. Leave the model bound to loopback and keep both ports off the public internet.

**What’s verified?** Local browser tests covered chat, mobile layout, preview and saved notes. [Cline CLI 2.14.0](chat/CLINE.md#what-has-been-tested) completed a file read across two streamed HTTPS requests with a scripted model. In a guarded live test through the editor API, Qwen chose the correct file, Cline read it and the reply matched its contents. The CLI also completed a [scripted correction](chat/CLINE.md#what-has-been-tested). The VS Code extension and LAN performance remain unverified.

## Coding performance

### Stock Qwen4 vs GA1A

**20 projects, two edits per project.** Qwen had to trace imports through 16 supplied Python files and return a patch for exactly two constants. The same 16 GB Jetson ran the same weights with **Short thinking on in every row**. Stock used unmodified llama.cpp. GA1A used boost. Only the interactive workflows received scripted replies when they asked.

| [Project edit test](quality/projects39/README.md) | Clear | Conflicting | Correct | Total wait |
| --- | ---: | ---: | ---: | ---: |
| Stock Qwen4 + Short thinking | 10/10 | 5/10 | 15/20 | 555 s |
| GA1A + Short thinking | 10/10 | 5/10 | 15/20 | **289 s** |
| **GA1A + Short thinking + Check task** | **10/10** | **8/10** | **18/20** | **513 s** |
| Same + optional Short review | 10/10 | 8/10 | 18/20 | 748 s |

**What helped?** With the same inputs GA1A cut elapsed time by 48%. With clarification it solved three more than stock in 7.7% less time. It gained four projects and lost one. Check task addressed eight of ten conflicts and asked one unnecessary question. These were small synthetic snapshots with one layout family. We scored file choices and values, without running an autonomous editor. The [new component work](quality/components40/README.md) was tested separately.

**Earlier 12-question comparison with all rules supplied.** GA1A finished 60% sooner with the same number correct. On [12 new tasks](quality/stock35/README.md) covering Python functions, code tracing, data and logic, stock generated **15.76 tokens/s** and GA1A **41.50 tokens/s**. Both solved 7/12 in a single attempt, in 400 and 160 seconds respectively. Both used the same IQ1_M weights and 32K context. **Thinking was on for both**, with a 512-token Short budget. Stock used unmodified llama.cpp without a draft model. We supplied all rules up front.

We then left three decisions open. The times include planning, scripted clarifications and any review.

| Same 12 original requests | Correct | Total wait |
| --- | ---: | ---: |
| Stock Qwen4 + Short thinking | 6/12 | 437 s |
| GA1A + Short thinking | 5/12 | 178 s |
| **GA1A + Short thinking + Check task** | **6/12** | **262 s** |
| GA1A · above + Short answer review | **9/12** | **441 s** |

**Why did both score 6/12?** On this set, GA1A started at 5. Check task recovered two conflicts with scripted user answers, missed the third and blocked one clear task with a malformed plan. That left six solves, matching stock in **40% less time**. Adding review fixed three more. The reviewed workflow still lost two tasks stock solved. [Scoring and timings](quality/stock35/README.md)

**Where did the 83% improvement come from?** On a [different set of 12 repairs](quality/clarify31/README.md), we compared GA1A with Short thinking against the same GA1A plus Check task and scripted replies. Conflicting tasks rose from 1/6 to 6/6. Clear tasks stayed at 5/6. That is **6/12 → 11/12**, five extra solves, or **+41.7 percentage points**. The 83% is the relative increase in solves on that conflict-heavy set. The user supplied missing information.

**The GA1A browser default is Check task on with Short thinking.** Check task reads the request with up to 256 thinking tokens. Short allows another 512 for the answer. Check answer is a separate, optional review. The raw server defaults to thinking off. The [GA1A editor API](chat/CLINE.md) defaults to Short and Check task. Raw API clients choose their own settings.

### Qwen4 and Claude on coding benchmarks

This earlier study used Check task before automatic private drafting.

| [Jetson Orin NX · 12 Python functions](quality/public32/README.md) | Check task | Answer review | Solved |
| --- | --- | --- | ---: |
| Short alone | Off | Off | 10/12 |
| **Check task + Short** | **On** | **Off** | **10/12** |
| Short with six preselected reviews | On | Short on six | **11/12** |

On these fully specified tasks, one check hit its token limit. The other eleven answers matched Short alone. A review corrected a prime-factor bug. [Clarifying conflicting rules](#when-should-qwen-ask-a-question-first) helped on a separate repair set.

**How did Claude compare?** Ten of those tasks had fresh sessions on every system. We used the same prompts and local checks. The function-only rule rejects extra prose.

| [Ten matched tasks](quality/comparison32/README.md) | As delivered | Code alone |
| --- | ---: | ---: |
| GA1A · Check task + Short | 8/10 | 8/10 |
| GA1A · same plus six Short reviews | 9/10 | 9/10 |
| Claude Sonnet 5 · Medium | 9/10 | 10/10 |
| Claude Opus 5 · Medium | 7/10 | 9/10 |

These are selected public HumanEval prompts with local tests. The small sample and different request budgets limit comparisons. These ten prompts have no stock comparison. Full repository work remains untested. [Published upstream benchmarks](UPSTREAM.md#published-coding-benchmarks) use different tasks and exclude GA1A.

**Reading the trials below** · Check task was off unless a trial explicitly includes it. “Drafting” in the decoding tests means DFlash2 proposing tokens during generation. [Draft while asking](chat/CHECK_TASK.md#draft-while-asking) starts a private answer while you decide.

### Can a second request catch mistakes?

**For difficult, self-contained problems, try Options → Check answer → Think while checking.** The first reply stays visible. The same model gets a fresh request with the question and its proposed answer. It can repeat an error or change a correct answer. You choose which version to use. No code runs.

In [12 new two-file Python repairs](quality/review27/README.md), each candidate needed all 82 checks. The last two rows include the first request, a separate review and both grades. We scored the review as returned, without picking the better version after seeing test results.

| First answer with Thinking off | Solved | Total time | Verified fixes/hour |
| --- | ---: | ---: | ---: |
| No review | 5/12 | 29 s | 615 |
| Check answer | 6/12 | 63 s | 343 |
| Check answer + Think while checking | **9/12** | 227 s | 143 |

The quick review recovered one truncated answer. With 512 reasoning tokens the reviewer corrected three logic errors and a formatting problem, keeping all five initial solves. On [30 earlier tasks](quality/review27/README.md#earlier-repairs) it improved 17 to 21 but broke one correct answer. On six matched tasks one Short first attempt and a Short review each solved five, taking 87 and 101 seconds respectively. These are small trials on single-line edits. The [chat settings](chat/README.md#check-answer) allow longer replies. Both review switches default off.

**Want to check only a failed reply?** Leave both review switches off. After you test the answer, choose **Options → Review last answer · Short** before sending another question. The model gets the original problem and answer again. Your unsent draft stays in the browser. Use Test repair to supply a new failure report instead.

[Replaying the measured requests](quality/fallback28/README.md) only for the six visibly unsuccessful answers would have kept 9/12 solves in 139 seconds. On the earlier set that rule reached 20/30 vs 21/30 when reviewing every answer. These estimates exclude your checking time. Some errors pass the displayed examples.

### Adaptive prompt batching

The Jetson reads exactly what you sent, including the conversation and any project context. **Adaptive prompt batching** changes how much of that input the model processes at once. It never rewrites the question or adds requirements.

In an [updated 32K session](jetson/resident24/README.md#add-adaptive-prompt-batching), choose **Options → Adaptive prompt batching**. For 129–512 formatted tokens, the Jetson reads up to 128 at once and skips prefix reuse for that request. All other lengths keep the ordinary 1,024-token limit and cache policy. Thinking and Direct decoding are independent. The control resets after one completed reply.

[Replaying two earlier fixes](quality/adaptive29/README.md) showed why the distinction matters. With drafting on, smaller chunks fixed a shared-ID counting bug, passing all 110 checks. The queue problem still needed Direct decoding. With Direct, smaller chunks solved both. These problems were selected because previous answers differed.

In [12 new two-file Python repairs](quality/adaptive29/README.md) with drafting on and Thinking off, every solution had to pass 82 checks. Each row includes all requests and grading, including failures. No manual review or session startup time is included.

| Prompt processing | Solved | Total time | Median time to first visible text |
| --- | ---: | ---: | ---: |
| Standard, up to 1,024 | 3/12 | 39.54 s | 1.47 s |
| Adaptive | 4/12 | 38.38 s | 1.66 s |
| Fixed at 128 | 5/12 | 42.96 s | 1.66 s |

Fixed 128 gained a second repair on a longer input, but median prompt processing for the four longer cases rose from 2.80 to 4.51 seconds. Adaptive kept it at 2.78 seconds. With Direct decoding, all three settings solved 4/12 and the smaller batches traded one correct answer for another. This is a small experiment, so batching remains optional. The fixed settings are available through the [private API](quality/adaptive29/README.md#what-changes-on-one-turn).

### When should Qwen ask a question first?

**[Check task](chat/CHECK_TASK.md) is on by default.** Qwen shows the goal and plan, then answers automatically unless it needs a decision. In [12 repairs](quality/clarify31/README.md), simulated clarifications raised conflicting tasks from **1/6 to 6/6**. Clear tasks stayed at **5/6**. Qwen asked one unnecessary question.

**While you decide**, standard settings let Qwen [draft privately](quality/overlap34/README.md) if it proposes a rule. Four confirmations after three seconds each saved **12.09 seconds** in total. Changing the rule added up to **2.52 seconds** on longer inputs. You must confirm or correct the rule before any answer appears.

**[Automatic component reuse](chat/CHECK_TASK.md#automatic-component-reuse)** starts with the files Qwen can see. It can trace supplied Python imports and privately prepare one independent helper before the proposed answer. On a correction it drops the branch and can recheck the helper. No file is written while you decide. In a [three-task pilot](quality/components40/README.md), two corrections received a helper. Both workflows solved all three.

**[Kite → light in Three.js](quality/scene38/README.md)** · After a three-minute decision, keeping all 21 child parts cut the correction from **33.75 to 12.98 seconds**. That saved 62% after the change and about 10% overall. We supplied the split and grip by hand. The split cost 21 seconds up front, both corrected scenes failed strict format checks and the child kept an arm error. This illustrates when overlap can pay. [Reusing whole rejected answers](quality/shared36/README.md) saved just 5% on four small corrections.

**For other models**, cache the original question and data as a shared prefix. Append check instructions last so the answer can reuse the input. [One long prompt](chat/CHECK_TASK.md#reuse-the-original-prompt-on-other-models) reused **97.4%** of its tokens. Short prompts reused much less.

### Should Qwen rewrite your request first?

**Prompt refinement changes the wording.** One [shipping request](quality/refinement30/prompts.py) said to pack a duplicate order only once. Qwen's rewrite told the developer to pack each one separately. Even keeping the original and adding a checklist can create conflicting instructions. One checklist applied a 40-hour overtime threshold to each day instead of each pay period.

[Qwen’s processor](https://huggingface.co/Qwen/Qwen4-35B-A3B#thinking-control) formats messages for the model and supports reasoning controls. GA1A [adds selected files and notes](chat/server.py) to your question. A separate call to restate the requirements costs extra time. We tested two versions of the proposed workflow. [Rephrase and Respond](https://arxiv.org/abs/2311.04205) studies a related approach.

**Keep the original wording.** On [12 new two-file Python repairs](quality/refinement30/README.md) with Thinking off and ordinary drafting, Qwen's rewrite recovered one format failure and broke one correct answer. Two rewrites and two checklists changed or lost a rule. We left automatic refinement out of chat.

| Request | Passed all 82 checks | Total time | Median wait for answer text |
| --- | ---: | ---: | ---: |
| Original | 5/12 | 36.29 s | 1.37 s |
| Replaced by Qwen rewrite | 5/12 | 70.83 s | 4.64 s |
| Original plus Qwen checklist | 4/12 | 85.88 s | 5.55 s |
| Edited by Codex before testing | 4/12 | 28.42 s | 1.32 s |

Times include Qwen preparation, answers and automated grading. The last row excludes the time to prepare the offline edits. Every passing answer survived 7,763 extra small inputs. A [later large-integer check](quality/refinement30/SECONDARY.md) exposed the same rounding error in all four versions of one task, leaving **4, 4, 3 and 3** surviving repairs. These were short, single-line changes. The trial leaves open whether asking a user to resolve a genuinely ambiguous requirement would help.

### What Direct decoding changed

**Leave DFlash2 token drafting on for routine work.** In [a new 32K comparison](quality/direct25/README.md), Direct gained two one-line repairs with Thinking off. It lost two on the smaller Short comparison. Ordinary drafting was faster on every pair. We used the same server, prompt, budget and tests for each pair and counted a solve only if the edited function and its caller passed all 82 checks.

| Thinking | Ordinary drafting | Direct decoding | Ordinary → Direct fixes per hour |
| --- | ---: | ---: | ---: |
| Off, 30 new Python repairs | 17/30 in 67 s | 19/30 in 101 s | 911 → 680 |
| Short, 6 preselected from those 30 | 5/6 in 87 s | 3/6 in 206 s | 206 → 52 |

These rates include model requests and automated grading. They exclude human review and one-time session costs. The six Short pairs reuse tasks, so keep the rows separate. A two-task difference is too small to predict the effect on your next repair.

**The earlier 4K replay used a different setup.** With identical tests, the same nine correction prompts and Short thinking, boost solved **10/12** projects in **233 seconds**. Direct decoding solved **12/12** in **398 seconds**. That’s 165 seconds more across the batch, or **71% longer**, before model switching. Boost still completed more verified fixes per hour, 155 versus 109.

**Thinking** controls how much reasoning the model can do before answering. **Direct decoding** changes how it generates tokens. The main model produces them without draft proposals. The replay used a separate 4K session. You can choose either setting independently. The switch applies to one reply. It never runs tests or sends more requests on its own.

**Why did the answers change?** We [replayed just the two earlier misses](quality/direct25/README.md#separating-the-draft-model-from-the-batch-size). Turning proposals off at 32K fixed the queue simulation. The second answer still miscounted shared IDs. Removing the draft model gave identical replies. Reducing the physical prompt batch from 1,024 tokens to 128 then reproduced the correct 4K answer exactly, still at 32K. One example is insufficient to recommend smaller batches across the board.

**Does a shorter draft help?** On [eight repairs chosen to investigate disagreements](quality/accuracy26/README.md), Direct and one-token drafts each solved six. Drafts of two, three and four tokens solved four, five and four respectively. Turning edit lookup off left all 32 answers unchanged. A one-token limit on the loaded server recovered the same six solves, but on six **new** repairs it tied ordinary drafting at 5/6 and took 17.3 vs 15.2 seconds. We kept the usual four-token setting.

**Should Direct run only while thinking or only while writing the answer?** [Four selected Short repairs](quality/selective28/README.md) took 72 seconds with ordinary drafting, 82 with Direct only on the final answer, 146 with Direct only during reasoning and 157 with Direct throughout. Ordinary drafting solved two and the other modes solved one each. Both partial modes lost a correct repair. They remain experimental code outside chat.

### First attempts and repairs on the same 12 projects

Each synthetic Python project required two functions and their caller to pass all 110 checks. Every row starts with the same 12 first answers on boost with Thinking off. The later rows include the cost of those answers, all selected corrections and grading. Times exclude manual review, model loading and restoration. Only the final row uses Direct decoding, and only for the corrections.

| Workflow | Extra requests | Projects solved | Batch time |
| --- | ---: | ---: | ---: |
| [First answers only](results/2026-12-13/lab-23/search/summary.json) | 0 | 4/12 | 57 s |
| [Short thinking on visible failures](quality/search23/README.md#measured-result) | 7 | 8/12 | 203 s |
| Add small-input checks and repair the new failure | 8 | 9/12 | 222 s |
| [Add a wider range of inputs](quality/search23/README.md#exploratory-wider-values), still on boost | 9 | 10/12 | 233 s |
| [Same checks and Short repairs with Direct decoding](quality/norm23/README.md#direct-decoding-fallback) | 9 | 12/12 | 398 s |

The roughly **sevenfold** increase from 57 to 398 seconds covers the whole test-and-repair process. The last two rows are the closest comparison for the switch itself. We chose the wider inputs after seeing a missed bug and replayed previously tested repairs. The isolated session also changed routing, context, batch size and library. These results don’t establish how often Direct decoding helps on new questions.

**What does thinking alone change?** In a [separate paired test](#when-thinking-earns-the-wait) on three Python tasks, each mode got one attempt per task. Thinking off solved 0/3 in an average of 16.2 seconds per task. Full thinking solved 3/3 in 57.2 seconds per task. Those averages come from a different task set and profile. We haven’t measured Full thinking alone on the 12 projects above.

## Choose how much work to spend on an answer

Browser chat starts with **Check task** and **Short** thinking. Turn both off for a quick reply. Hover, focus or tap **?** for help. Verify code independently.

These controls are in the [GA1A browser helper](chat/README.md#response-options). On a Mac with the experimental runtime installed, run `./Qwen4.command --lab` for plain chat or `./Project-Chat.command --lab` for a repository. For a trusted single-user gateway on the Jetson, use `QWEN4_EXPERIMENTAL_LAB=1 python3 -B chat/lan.py "$LAN_IP"` from the updated source checkout. Ordinary launches keep the model switches disabled. These model switches apply to the browser helper only.

| Control | Value and observed result | What it does |
| --- | --- | --- |
| [Check task](chat/CHECK_TASK.md) | **High · 6/12 → 11/12** with user decisions | Shows the plan, asks about missing rules and prepares shared work privately. |
| [Test repair](chat/README.md#test-repair) | **High · 22/52 → 36/52** with targeted Short retries | Supplies a failure and a comparison case. |
| [Thinking](#when-thinking-earns-the-wait) | **High · 0/3 → 3/3** on interacting rules | Choose Off, Short, Full or On failure. |
| [Think while checking](quality/review27/README.md) | **High · 5/12 → 9/12** with Short review | Adds reasoning to Check answer. Can introduce errors. |
| [Check answer](chat/README.md#check-answer) | **Medium · 5/12 → 6/12** without reasoning | Shows a separate second opinion. |
| [Small inputs](quality/search23/README.md) | **Medium · 8/12 → 9/12** after repair | Finds counterexamples using results you supply. |
| [Direct decoding](quality/direct25/README.md) | **Medium · 17/30 → 19/30** with thinking off, **5/6 → 3/6** with Short | Skips draft proposals. |
| [Adaptive prompt batching](quality/adaptive29/README.md) | **Medium · 3/12 → 4/12** | Reads short prompts in smaller chunks. |
| [Looping](quality/probe22/README.md#eight-layer-placement) | **Low · 4/12 → 5/12** on one screen | Repeats layers 16–23. |
| [More experts](quality/norm23/README.md) | **Low · 8/12 → 8/12** | Routes to 16 experts per layer. |
| [Token calibration](quality/norm23/README.md) | **Low · 8/12 → 6/12** | Rescales the 16 expert weights. |

**Direct decoding, Looping, More experts and Token calibration are experimental and apply to one completed reply.** Choose one of Direct decoding, Looping and More experts. With `--lab`, each trial needs an idle boost server, temporarily interrupts ordinary access, and uses a separate 4K session without drafting. Allow roughly 50 seconds for loading and restoration plus the answer itself. Keep prompts short. Preview does not switch models. [Setup, limits and rollback](quality/norm23/README.md#one-turn-experiments)

### Switch Direct decoding without reloading

For several mixed replies, launch [the optional 32K session](jetson/resident24/README.md) with `./Qwen4.command --resident` or `./Project-Chat.command --resident`. Start with idle boost. Use the same **Direct decoding** switch for one reply. Leave it off for ordinary drafting. The terminal owns the model until you press Control-C. Other clients lose access to the normal service for the whole session. Looping and More experts still require `--lab`.

In [three matched pairs](quality/switch24/README.md), all six answers were correct. The model stayed loaded and made zero draft proposals on Direct replies. The three ordinary requests took 4.19 seconds combined and the Direct requests took 9.07 seconds. These short checks measure switching and generation, separate from the 4K coding replay.

## How well does it fix bugs?

**When the examples pass, check boundary inputs.** On [12 two-file bugs](quality/probe22/README.md), two and four checks per function both led to 7 complete repairs. A follow-up search of small inputs found three missed bugs. Sending the failures back raised the total to 9 in 218 seconds versus 164 seconds. This was an exploratory follow-up. [Test repair](chat/README.md#test-repair) lets you paste reviewed outcomes and preview the selected pair. Chat cannot run your tests.

**On 16 new two-module Python projects, targeted Short retries raised the score from 4 to 11 complete fixes.** Give each visibly failing function one fresh request containing its previous implementation and two test outcomes. Keep working functions and retest the caller. The benchmark harness selected 12 extra requests across 11 projects based on visible checks. Model time rose from 89 to 329 seconds and grading from 1.65 to 2.29 seconds, for totals of 91 and 331 seconds. Human review was outside the timer. Two answers still passed the examples but failed hidden cases. These are synthetic projects. [Try the opt-in correction helper](quality/round19/README.md#correct-a-specific-failure) · [See the tradeoffs](quality/round19/README.md#independent-short-result)

**Should retries use fewer tokens?** On [12 new projects](quality/budget21/README.md), 256 and 512 reasoning tokens both reached 10 solves. Replaying the 12 correction prompts from the earlier 16 projects, 256 saved 88 seconds but lost two working fixes. Keep 512 for reported failures. The [supervised helper](quality/budget21/README.md#try-a-supervised-correction) lets you review one request after testing a function.

**Does looping save time with thinking on?** On [three matched corrections](quality/budget21/README.md#can-layer-looping-shorten-a-correction), three passes reduced estimated non-answer tokens by 15%. Both depths solved all three, but the extra passes increased request and grading time from 99 to 157 seconds. Boost keeps one pass.

**On 16 more complex Python bugs, a full-function retry raised the score from 5/16 to 11/16** compared with the one-line workflow below. It took 119 seconds instead of 74 across the set. The extra room let Qwen track state in loops, including whether a comma appears inside a quoted field. All 11 fixes passed three extra checks each. [Try the full-function helper](quality/round19/README.md#try-one-full-function).

**On 24 unseen Python bugs, one targeted retry raised the score from 10 to 14 complete fixes.** When the first answer failed an example or the reply rules, we started a fresh request with two examples and left out the broken expression. We stopped the retry at the first newline. All ten original solves survived. Including grading, time rose from 62 to 93 seconds. Three answers passed the examples and still failed independent tests. This trial covers single return expressions. [Try the prompts or generate the API body](quality/repair18/README.md#try-the-two-prompts). This trial used a separate repair harness.

A search box sends two requests. The older one finishes last and overwrites the newer result. In a [JavaScript repair test](quality/repairs/tasks.py), Qwen with Full thinking chose the patch that ignored stale completions and kept the last good result when the current request failed. It also solved Python pagination with tied timestamps and C++ time bucketing before the Unix epoch. It missed duplicate webhook deliveries after retries.

| [12 repairs across Python, C++ and JavaScript](quality/repairs/README.md) | Off | Short | Full |
| --- | ---: | ---: | ---: |
| Passed every check | 0 | 3 | **6** |
| Wrong reply format | 10 | 4 | 3 |
| Total time for 12 requests, first pass | 70 s | 182 s | 317 s |

The model chose three edits from supplied alternatives for each problem. Both passes produced the same scores. Ten Off answers missed the three-letter format, so these results tell us little about how well Off writes code from scratch. The automatic selector saved about 30% of the wait but lost two Full solutions.

In a [later test on the same repairs](quality/feedback17/README.md), we checked the proposed patch against a new example and allowed one correction from the passing choices. With thinking Off, this recovered four solves. Giving the example up front produced six correct patches, but changing the order of the options dropped that to one in one ordering. Asking for the exact code fragments gave four repairs that worked across all three orders. These tasks measure selection from prewritten code. Project Chat itself never runs a proposed edit.

## What fits in 16 GB

The GPU and CPU share memory. The main model file and its lookup table total **22.35 GB** on disk. The runtime maps the 11.52 GB table from NVMe and reads the rows it needs. That leaves room for a separate draft model and a long conversation on the same board.

The everyday **boost** profile has a 32,768-token window. With **wide**, the model passed all four retrieval and editing checks using **44,006 tokens of synthetic source** in a 49,152-token window. Reading that much code took 165.15 seconds for the first answer. A follow-up that reused the cached prefix took 1.10 seconds. [Context measurements](ROUND7.md)

For many questions, choosing the right files matters more than fitting the whole project. On a 742-file synthetic repository, Project Chat found the three relevant files and returned the first correct answer in **1.94 seconds**, including indexing. Sending all 28K tokens took **87.46 seconds**. The questions used distinctive names, which made those files easier to find. [Search trial](results/2026-12-12/lab-06/search.jsonl)

If you know the symbol, use its exact spelling in your question. When two lines in the selected passage match the same number of terms, search now favors the named declaration. This brought the definition into view in [three synthetic cases](index/README.md#exact-declaration-coverage--2026-12-12) without increasing the 10 KB budget.

## When thinking earns the wait

**Repeating internal layers slowed direct coding on this Jetson.** On [12 new Python functions](quality/loop20/README.md), one pass solved 8 in 128 seconds. Two passes solved 7 in 170 seconds and three solved 7 in 221 seconds. Thinking and speculative drafting were off for all three configurations. The loop adapter stays experimental. These timings describe the isolated comparison, separate from normal boost.

In a separate [Python test](quality/README.md), Qwen wrote three functions from scratch. One had to resolve simultaneous moves. The first answer checked for a two-step move even though each move could only cover one step. With thinking enabled, it compared the destinations directly and passed all ten movement checks.

| Paired coding test | Thinking off | Thinking on |
| --- | ---: | ---: |
| Generation speed | **45.11 tokens/s** | **37.06 tokens/s** |
| Average time to finish | 16.2 s | 57.2 s |
| Total tokens generated | 1,989 | 6,196 |
| Problems fully solved | 0 of 3 | **3 of 3** |
| Checks passed under the original rules | 10 of 38 | **38 of 38** |
| Checks passed with two extra imports allowed | 19 of 38 | **38 of 38** |
| Additional checks on those same answers, imports allowed | 114 of 360 | **360 of 360** |

Speed includes reasoning tokens. Thinking roughly tripled the number of tokens generated per answer. Each mode produced one answer per problem. The extra checks exercise more inputs on the same six answers.

In [Project Chat](chat/README.md#thinking), **On failure** starts with answer thinking off. When a test fails, paste the failure or start your follow-up with `Bug:` and include the expected and actual results. That message gets Short. Ordinary follow-ups go back to Off. Check task adds a planning call even when answer thinking is off. It cannot run tests or edit your files. The [GA1A editor API](chat/CLINE.md) defaults to Short and Check task. Raw API clients choose their own settings.

Browser chat starts on **Short**. Choose **Off** for routine edits. Try **Full** for debugging or interacting constraints, then run your project tests. **Short** requests 512 reasoning tokens and **Full** requests 1,536. Preview shows which budget will be used.

**Low · Trial** changes native reasoning effort while keeping Full’s 1,536-token cap. To try it, run `QWEN4_EXPERIMENTAL_LOW=1 python3 -B chat/lan.py "$LAN_IP"` on the gateway host and select Low for your next request. Restart without the variable to hide it.

In a [six-question development comparison](quality/effort/README.md), Low and High both matched all three single-line edits. Low took **6.63 seconds total** against High’s 16.34. On three separate patch choices, Low missed a required reply format and took 33.93 seconds against High’s 31.59. We kept the defaults and reserved [18 unseen edits](quality/edits/README.md) for independent evaluation.

On [six longer edits](quality/edits_more/README.md), Low cut total wait by **about 27%** in both orders, though the median request took longer. Both modes matched five reviewed edits. The sixth needs review.

## How fast is it in everyday use?

The [matched comparison](results/2026-12-12/lab-16/confirmation/compare/summary.json) used one loaded model, one user, thinking Off and fresh prompts. The new 32K boost profile uses four draft proposals and reuses expert weights. Rates pool generated tokens over summed generation time.

| Workload | T7 tokens/s | Boost tokens/s | Boost including overhead |
| --- | ---: | ---: | ---: |
| Original three longer requests | 45.07 | 51.37 | 48.41 |
| Newer three longer requests | 41.73 | 47.83 | 45.21 |
| All six longer requests | 43.38 | 49.71 | 46.91 |
| Six short requests | 43.21 | 48.07 | 42.72 |
| Three edits | 57.16 | 57.53 | 39.98 |

The six longer answers took 120.37 seconds in total, down from 132.46. Output lengths changed. Both builds hit two short output limits and matched all three edits. The [quality checks](jetson/round16/README.md) are separate. These development tasks cannot predict speed or correctness across a new repository.

Project Chat now [reports timing by stage](chat/README.md#keeping-it-fast), including token counting and time to first final text. A separate [CPU profile](jetson/tune/SAMPLER.md) found that Full bypassed compact sampling on every call, but sampling used just 0.56 seconds of thread CPU time during 28.21 seconds of generation.

The [limited answer reminders](jetson/contracts16/README.md) apply to some plain first messages in English with thinking Off. They may reduce prefix reuse on the next turn. The previous 32K build is available with [`--t7`](SETUP.md).

### Orin NX Super and the speed target

Click **Power status** when the gateway runs on the Jetson, or use the optional macOS launcher’s `./Qwen4.command --power-status` to see the active mode, GPU limits, current temperatures and fan-controller status. Both checks are read-only. The `--boost` inference profile leaves board power settings alone.

The tested Orin NX 16 GB runs **MAXN at a 918 MHz GPU ceiling** on JetPack 6.2.2 and CUDA 12.6. It already uses the fastest GPU setting on this image. A [Super flash](POWER.md) would add 40 W and MAXN_SUPER, both with a 1,173 MHz GPU ceiling. The Super image has no standard MAXN entry. Its 25 W setting drops to 408 MHz. A per-request 25 W to 40 W switch needs verified cooling, automatic recovery and a tested reboot-free round trip first. No Super speeds have been measured here. Peak sampled temperature on the sustained MAXN run was **51.0 °C**.

We haven't established the board's maximum speed. **50 sustained coding tokens/s on unseen work** remains the target, with correct answers, responsive edits and enough free memory to keep serving. [Hardware](HARDWARE.md) · [Power modes and recovery](POWER.md)

## What made the difference

Ratings reflect usefulness for getting correct code in these trials. Low includes options with limited evidence. Timing is separate. Results come from different tasks and cannot be added together.

| Change | What it does |
| --- | --- |
| [Check task](chat/CHECK_TASK.md) · on by default | **High for conflicting rules · 6/12 → 11/12** with user replies on 12 repairs. Clear tasks stayed at 5/6. Cache the original prompt to reduce repeated reading. |
| [Targeted repairs](quality/IMPROVING.md#two-file-repairs-on-boost) | **High · 22/52 → 36/52.** Retry with a failing example and Short thinking. |
| [Short answer review](quality/review27/README.md) | **High · 5/12 → 9/12.** A separate pass checks an edge case. Keep the original for comparison. |
| [Output guidance](jetson/contracts16/README.md) | **Medium · two development fixes.** Reminders helped with calendar arrays and event quotas. |
| [Search](index/README.md) and [memory](memory/README.md) | **Medium · [11 irrelevant recalls removed](memory/RECALL.md).** Find declarations and limit notes to relevant symbols. |
| [Boost](jetson/round16/README.md) | **Low · unchanged at 4/4 functions and 3/4 JSON tasks.** The main gain was throughput. |

**Under the hood** · [Model storage](QUALITY_AND_SSD.md) · [Speculative decoding](jetson/profile.boost) · [Verification](jetson/five12/README.md) · [Expert reuse](dot-experiment/group15/README.md) · [Prompt lookup](jetson/router/ROUTING.md) · [Sampling](jetson/tune/SAMPLER.md) · [Quality checks](quality/round16/README.md) · [All control ratings](#choose-how-much-work-to-spend-on-an-answer)

## Where does the project data live?

The Jetson keeps the model and can reuse the beginning of a recent prompt in memory. That cache can disappear when another request takes the slot. Neither chat nor notes train the model.

**Project Chat** builds a [search index](index/README.md) and stores [notes you explicitly save](memory/README.md) under `~/.local/share/qwen4` on the machine running the helper. Run the [gateway with a checkout on the Jetson](chat/LAN.md#optional-project-search-and-memory) to keep both there. These files are unencrypted. The browser receives the excerpts and notes it displays.

Try “Why can an old request overwrite a newer result? Show a regression test.” Choose **Preview** to inspect the selection before **Check task** or **Send** calls the model. Use **Save note** for a decision or a verified fix. The helper can suggest code changes but has no file-writing or command tools. Direct API calls bypass this helper and its project memory.

When saving a **Verified fix**, enter a symbol such as `Billing.retry` or a module such as `jobs/queue.py` to require that exact name in future questions. This removed 11 irrelevant recalls on [eight synthetic questions](memory/RECALL.md). Leave the field blank if you may search by symptom alone.

## Next steps

Our next [coding quality comparison](quality/IMPROVING.md) prioritizes correct fixes per hour, including failed attempts and verification time. To help reproduce the build, report your board, JetPack version, profile, prompt size, cache state and results on a synthetic example. Remove credentials, device identifiers and private code first.

[Privacy and sharing](PRIVACY.md) · [MIT license](LICENSE) · [Third-party notices](THIRD_PARTY.md) · [Earlier benchmarks](BENCHMARKS.md) · [Pinned runtime](snapshots/2026-12-12-boost/upstream) · [Rebuild instructions](CODING_RUNBOOK.md)
