# Qwen4_Jetson_NX_16GB_GA1A agent instructions

Apply these instructions throughout this standalone repository. Work from its root on local `main`. Keep the source checkout, Jetson runtime and private test checkouts separate. Browser and API clients can use the headless gateway. The Mac launchers are optional.

## Start every task

1. Run `git status -sb` at the repository root. Confirm local `main`, inspect staged and unstaged changes and preserve unrelated work, including edits in the same file.
2. Read the [overview](README.md), [current results](RESULTS.md) and [roadmap priorities](ROADMAP.md#harness-priorities). Find the relevant row below. Check the latest [journal entries](JOURNAL.md) for the last decision and any rejected approaches.
3. Pick a [next test](ROADMAP.md#next-tests) for performance work. Before an experiment, state the hypothesis, control, success criteria and rollback. Change one thing at a time. Get explicit approval before [higher-risk work](ROADMAP.md#discussion-required).
4. Read [privacy rules](PRIVACY.md) before accessing real projects or collecting results. For documentation and local changes leave the Jetson as found. Before a live trial follow the [device procedure](#run-jetson-experiments-safely).

For “continue”, “keep going” or “next section”, resume active work from its last verified step. Check [Results](RESULTS.md) and the latest [journal](JOURNAL.md) for the harness decision. Once the current evaluation is complete, take the first unchecked step in [Harness priorities](ROADMAP.md#harness-priorities). Record the outcome and evidence there before advancing. Leave unrelated backlog items, paused trials and reserved tasks alone.

## Pick the right entry point

| Task | Start here | First check |
| --- | --- | --- |
| Question type, specialist or thinking budget | [Chat guide](chat/README.md), [specialists](chat/specialists.py), [thinking](chat/thinking.py) | Test explicit choices and automatic matches separately. Compare answer quality with a direct reply. |
| Jetson KV snapshots | [25K snapshot result](quality/snapshot52/README.md), [cache footprint](QUALITY_AND_SSD.md#actual-cache-footprint-and-mflashkv-decision) | Use the [isolated launcher](jetson/snapshot52/README.md) only on an idle slot. Keep transcript replay available. Approval covers temporary slot files on the Jetson SSD only. |
| History, slow follow-ups or context limits | [History results](quality/switch55/README.md), [Cline restarts](quality/cline55/README.md), [editor](chat/editor.py) | Trace retained messages and file reuse. Test the same follow-up with different earlier rules, then return to the cached task. |
| Retrieval and project memory | [Bundles](project_context/README.md), [index](index/README.md), [search failures](chat/UNSEEN.md), [notes](memory/README.md) | Check exact symbols, stale excerpts and isolation between checkouts. |
| Coding, maths or reasoning benchmarks | [Quality plan](quality/IMPROVING.md), [standard benchmarks](quality/STANDARD_BENCHMARKS.md), [grading](quality/README.md) | Freeze fresh tasks and the scoring rules. Separate first attempts, retries, tools and format failures. |
| Workstation model selection | [Model selection](ga1a_os/PROJECT.md#model-selection), [session](ga1a_os/ista_session.py) | Run `python3 -B -m unittest ga1a_os.test_ista_live ga1a_os.test_ista_quick ga1a_os.test_moon ga1a_os.test_ista_modes ga1a_os.test_ista_harness ga1a_os.test_model_selection ga1a_os.test_unified`. Only switch a verified idle reference installation. Default to ISTA 64K Quick on the updated workstation. Keep the 32K FP16 fallback and legacy owner handshake. On the reference board, keep [resident ISTA 64K](ga1a_os/ISTA_RESIDENT.md) as owner and `ga1a --qwen4` as a temporary alternative. Test with `python3 -B -m unittest ga1a_os.test_ista_resident ga1a_os.test_ista_gateway`. Preserve the signed Qwen4 fallback. Check separate Qwen4 and ISTA histories, [8K to 32K resizing](jetson/ista132/README.md), both input guards, [32K prefix reuse](jetson/ista133/README.md), restoration and renewed gateway access. For long prompts run `python3 -B -m unittest discover -s jetson/ista133` and `python3 -B -m jetson.ista133.report`. For [short repairs](jetson/ista134/README.md) run the jetson/ista134 and quality/ista134 suites and `python3 -B -m jetson.ista134.report`. Keep the six new tasks out of fresh comparisons. |
| HorizonKV side project | [Offline port](horizonkv/README.md), [device gate](horizonkv/README.md#jetson-gate) | Run the horizonkv suite and both synthetic graph checks against a disposable copy of pinned llama.cpp. Leave ISTA and boost72 intact. Follow the storage and downtime rules before device work. |
| Glimmer IQ2_S · current priority | [Project](glimmer/README.md), [intake](glimmer/BASELINE.md), [next step](ROADMAP.md#glimmer) | Keep ISTA online. Staging only on the reference board until explicitly approved downtime. Run `python3 -B -m unittest discover -s glimmer`, the portability suite and `python3 -B -m glimmer.check`. Keep builds, model files and histories separate. |
| ISTA IQ2_S side project | [Speed plan](ista/README.md), [controls](ista/BASELINE.md) | Run `python3 -B -m ista.check` and the ista and portability suites. Follow this track only for ISTA requests. Keep boost72 intact. Use `python3 -B -m ista.progress` for the [Round 130 control](jetson/ista130/README.md) and `python3 -B -m ista.repairs` for the original matched study. Keep [specialist 512](quality/ista114/README.md) isolated. The original 26 repairs, six Round 134 tasks and [six Round 135 projects and four confirmation projects](jetson/ista135/README.md) are used. For multi-file work run the quality/ista135 and jetson/ista135 suites and `python3 -B -m jetson.ista135.report`. Keep Qwen4 and ISTA harness policies separate. For [larger paired repairs](jetson/ista136/README.md) run the quality/ista136 and jetson/ista136 suites and `python3 -B -m jetson.ista136.report`. Check the acknowledged model and pair capability, independent approvals, stale checks, rollback and both undo steps. Grade only reviewed synthetic edits. Keep paired edits opt-in. All eight Round 136 projects are used. For [ISTA corrections](jetson/ista137/README.md) run `python3 -B -m unittest ga1a_os.test_ista_correction`, the quality/ista137 and jetson/ista137 suites and `python3 -B -m jetson.ista137.report`. Keep the nine Round 137 projects out of fresh comparisons. For [budget replays](jetson/ista138/README.md) run the jetson/ista138 suite and `python3 -B -m jetson.ista138.report`. Compare per-request thinking limits within each workflow and separate first-pass, supervised and diagnostic results. Preserve one opt-in correction, fresh sharing and save decisions, stale guards and separation of visible evidence from hidden grading. Never execute project proposals. |
| Another Qwen4 release, size or precision | [Model comparison](#design-for-the-next-qwen4-model), [memory and storage](QUALITY_AND_SSD.md), [inventory](portability/README.md#inspect-a-candidate) | Compare metadata and memory requirements before loading weights. Run the `portability` suite. |
| Browser, Cline or LAN | [Browser](chat/README.md), [Cline](chat/CLINE.md), [editor bridge](chat/editor.py), [gateway](chat/LAN.md) | Identify which client owns the history. Start with the [local fixtures](#test-locally-first). |
| Long jobs or recovery after interruption | [Long-task milestones](LONG_TASKS.md#seven-milestones) | Identify the stop reason. Reproduce on a disposable project before changing how jobs resume. |
| GA1A OS or installer | [Five components and device plan](GA1A_OS.md), [current step](ROADMAP.md#ga1a-os), [performance budget](BARE_METAL.md) | Run `python3 -B -m unittest discover -s ga1a_os` and `python3 -B -m ga1a_os.baseline` offline. Read [Round 84](jetson/speed84/PLAN.md) before considering another CUDA change. For a private install use the [package](ga1a_os/PACKAGE.md) and [headless guide](ga1a_os/HEADLESS.md). Check owner sessions and do not disable an unrelated service. Keep the preflight archive separate from the serving runtime. Follow [discussion requirements](ROADMAP.md#discussion-required) before system changes. |
| Release checks and upgrades | [Updates](ga1a_os/UPDATES.md), [package](ga1a_os/PACKAGE.md), [release checks](PRIVACY.md#before-sharing) | Run the GA1A OS suite with a disposable home. Keep GitHub checks optional, upgrades explicit and the engine unchanged. Test signed upgrades with disposable keys. Keep the release signing key outside Git. Never publish on a routine push. |
| Setup, profiles or rollback | [Setup](SETUP.md), [known baseline](#known-working-baseline--2026-12-12), [recovery](snapshots/2026-12-12-boost/README.md) | Check the remembered profile and running state. The snapshot shares the SSD. Recovery boot and a clean second-board installation remain untested. |
| CUDA, drafting or inference routing | [Build runbook](CODING_RUNBOOK.md), [compiled rules](jetson/router/ROUTING.md), [route probes](jetson/check_routes.py) | Check the [prior GPU work](#before-changing-the-inference-engine) and baseline parity. Change inference routing in the router. |
| Documentation or release | [Results](RESULTS.md), [journal](JOURNAL.md), [release checklist](PRIVACY.md#before-sharing) | Check claims against saved evidence and verify links in the staged version. |

Run the [relevant local tests](#test-locally-first) and follow the [commit checklist](#finish-the-task). Check paths and defaults before reusing historical scripts.

## Coding clients

Prioritise the [headless API and Cline](chat/CLINE.md) for long coding sessions. Check context use, explicit approvals, persistence after restarting the client and recovery from incomplete work. Preserve raw endpoints. Keep [request accounting](chat/CLINE.md#see-what-stopped-a-request) content-free and check each rendered step against the active slot. Test [stalled work](LONG_TASKS.md#5-detect-stalled-work) and worker recovery on disposable projects. Keep saved client history opt-in and outside checkouts. Use [Claude Code](chat/CLAUDE_CODE.md) for restricted one-file reads only. Test client changes on disposable fixtures with local-only providers before any live comparison.

[Private progress](chat/PROGRESS.md) requires an explicit save between steps. Keep task records outside checkouts, restrict reuse to the same verified checkout and never treat recovery as permission to execute actions. Run `python3 -B -m quality.progress60.check` with the chat and memory suites for changes. Use disposable homes and projects.

[Supervised module plans](chat/PROGRESS.md#plan-across-modules) use explicit dependency and file lists. Preserve baseline, dependent and application checks, fresh approval of every excerpt, generation checks and review after edits. Never run a check label. Use `python3 -B -m quality.modules63.check --cline` on disposable projects to verify exact multiline handoffs through the headless API and Cline CLI. Keep the [single-line transport](chat/CLINE.md#preserve-multiline-handoffs) opt-in.

[Supervised renewal](quality/renew59/README.md) uses explicit client records only. Never infer confirmed rules from transcripts or renew with a pending decision. Keep ordinary client history intact. For changes run `python3 -B -m quality.renew59.check` and `python3 -B -m quality.renew59.cli` with local scripted providers.

[Paired reads](quality/tool_reads/README.md) require an explicit `/read-pair` on a new Cline task. Keep both paths user-supplied, approvals in Cline and the combined follow-up intact. Run `python3 -B -m quality.tool_reads.bridge` on the disposable CLI fixture for changes. Keep all nine lookups out of fresh comparisons.

[Bounded retries](quality/stall66/README.md) require durable reservation before dispatch. Compare stable evidence, check IDs and change digests. A new explanation must never reset the budget. Run `python3 -B -m unittest discover -s ga1a_worker` and `python3 -B -m quality.stall66.check` for changes.

[Recovery](quality/recovery67/README.md) uses a private journal and explicit files in a separate isolated workspace on one volume. Reconcile the active digest before any write. Check both the approved input snapshot and the result. A conflict requires inspection. Do not run check labels or generated code. Run `python3 -B -m quality.recovery67.check` on disposable files.

[Headless jobs](ga1a_worker/README.md) run only from an explicitly submitted plan on an isolated working copy. Test the CLI with `python3 -B -m quality.worker68.check`, `python3 -B -m quality.worker68live.local` and `python3 -B -m quality.worker68live.scale`. Preserve job-scoped consent, exact approval digests, cancellation and rollback. Distinguish [live edits](quality/worker68live/README.md) from scripted completion.

[Definition and caller previews](index/README.md#find-a-python-definition-and-caller) require an explicit file list. Keep the suggested pair separate from Cline approvals. Run the index suite and the [synthetic comparison](quality/usage74/README.md) for changes. Treat the Round 74 cases as used.

[Worker checks](ga1a_worker/README.md#optional-json-contracts) use a plan-owned schema registry and optional operator-selected Ruff 0.14.10. Set `GA1A_TEST_RUFF` to the trusted absolute executable path for the worker suite and run `python3 -B -m quality.worker76.check "$GA1A_TEST_RUFF"` on the disposable fixture. Keep the queue outside Git.

[Calculator](quality/calculation51/README.md) changes must preserve unqualified requests, validate the selected operation and use only original job rows for schedules. Run the calculator, chat, loop51 and grading suites. The Round 77 and 78 examples are used.

[Worker dependency reads](ga1a_worker/README.md#group-dependency-reads) include only the direct outputs declared by the plan. Keep model suggestions advisory. For the [Arcfall trial](quality/arena79/README.md), test only the reviewed example with `node quality/arena79/check.cjs`. Keep live job files separate. Never run raw proposals.

[Functional verification](ga1a_worker/README.md#optional-host-verification) requires a trusted host callback and a reviewed, versioned contract. Keep contract names as data. Verify scoped reads, preflight, approval, bounded retries and final checks with the worker suite. [Lunar Freight](quality/freight80/README.md) uses a separate offline browser fixture for the synthetic puzzle only. Use `python3 -B -m quality.freight80.negative` for deliberate failures and `node quality/freight80/accept.cjs` for the reviewed release. Never point the release test at the queue. The original and corrected runs share a task bank.

[Verified repairs](quality/repairs82/README.md) use 512 thinking tokens by default after a trusted rejection on new Off plans with at least 2,048 total tokens. Preserve explicit choices, saved plans, approval and attempt limits. [Waiting for repeated failures](quality/repeat81/README.md) is a separate opt-in policy. Keep the nine movement faults and 20 Python tasks out of fresh comparisons.

## Project direction

Build GA1A as a reusable harness for current and future Qwen4 releases, including larger models. The reference system is Qwen4-35B-A3B IQ1_M on a Jetson Orin NX with 16 GB of shared RAM. Help one user understand a large repository, write and edit correct code and recall approved decisions across chats. Keep project data private and SSH reliable. Let work span many context windows within a fixed memory budget.

Keep [stable upgrades](ga1a_os/UPDATES.md) independent of image qualification. The resident ISTA service uses the signed 1.13.0 installation for common helpers. The original boost72 gateway is the fallback. Check the first open [GA1A OS item](ROADMAP.md#ga1a-os) for outstanding publication and device checks.

Follow the [roadmap](ROADMAP.md#harness-priorities) in order. Improve workflow selection and answer quality for coding, maths, logic and general questions. After [switching](quality/switch55/README.md) and [same-model refinement](quality/refine56/README.md), keep complete history and the original request in the API and Cline. Both selectors dropped earlier rules. Reserve new tasks for future trials and qualify answer limits before judging wording. The one-checkpoint setting and snapshot endpoints belong to the isolated trial only. Develop [long-running work](LONG_TASKS.md) across context windows and restarts. Keep [worker permissions](ga1a_worker/README.md) specific to the submitted job. Never treat a plan, saved conversation or model response as write or command authority.

### Design for the next Qwen4 model

- [Round 62](quality/repair62/README.md) uses [whole-response parsing](quality/response_format.py) in the synthetic lab. Keep strict scores and normalized choices separate. Reserve no Round 62 tasks for new comparisons. Keep helper and caller tests private during inference. Review completed synthetic functions locally and run them only with the restricted grader. Use the independent timing prompts for throughput only.
- [Round 61](quality/variants61/README.md) used all 12 paired patch choices and caller examples at 8K. Keep IQ1_M boost as the 32K reference. Compare fresh authored repairs with independent caller checks before revisiting defaults. Check memory again before trying a larger target. Keep the original task, relevant definitions and caller evidence together across [multi-module plans](LONG_TASKS.md#4-break-the-goal-into-verifiable-steps).

- Share task selection, context retrieval, approved project memory, planning, tools, verification and recovery across models. Keep model-specific templates, thinking limits, decoding and hardware settings in adapters or configuration. Prefer one simple workflow. Add a special case or extra model call only when fresh tests show a benefit.
- Test the same harness on newer Qwen4 releases, higher-precision versions of the same checkpoint and larger Qwen4 variants. Record which variable changed. Use a separate qualified host when a candidate exceeds the Jetson’s memory budget. Preserve the working boost installation and follow the [portability checks](portability/README.md#requalification-checklist) for the tokenizer, draft model, cache, quality and speed.
- For each candidate, first compare direct answers with the unchanged harness on the same fresh tasks under matched budgets. Compare the gain or loss within each model before tuning it. Report first-pass quality, verified results, elapsed time and memory separately. Revisit strategies that failed on the smaller model and confirm any new default on unseen tasks.
- Use the [upgrade comparison](portability/HARNESSES.md) to recheck planning and self-correction on frozen samples. Preserve the scores and direct controls. Test tool use, execution feedback and file selection separately.

## What to optimize

Use boost72 as the [GA1A OS](GA1A_OS.md) performance baseline on the qualified reference device. Keep boost for rollback and historical controls. Prefer reversible Linux, CUDA and inference-library changes. Consult the relevant sections below for previous decisions and test cases already used.

- Prioritize [correct fixes per hour](quality/IMPROVING.md), first-pass solves and time to a verified fix. The six-task development workload passed 50 tokens/s. Investigate **60 sustained generation tokens/s** as a secondary research target while preserving answer quality, editing performance and available memory. Reduce first-answer latency on **20K–30K fresh inputs**. Measure cached continuations separately.
- Improve file selection while protecting exact symbol matches. Keep note saving explicit and project-scoped. Indexes, notes and cached prefixes serve different purposes. None trains the model.
- Test when thinking earns its extra latency. Keep Off, Short and Full available. The [12-task repair trial](quality/repairs/README.md) lost Full solves under automatic selection. Keep Auto experimental and use fresh tasks for future validation. Report format failures separately. Keep [native Low](quality/effort/README.md) opt-in. Neither Low nor zero penalty passed both development screens. Preserve the [held-out edits](quality/edits/README.md) for a predeclared comparison.

### Repairs and feedback

- [Round 18](quality/repair18/README.md) supports one optional fresh rewrite after visible failure for short Python return expressions. Leave normal chat unchanged. All four task banks and the extra cases are used. Reserve fresh multi-file work for further validation. The prompt helper prints requests only.

- [Round 19](quality/round19/README.md) allows a full function as a final, optional recovery after both short attempts fail public checks. Count each coordinated patch once, including all module checks, caller regressions, reassembly and failed requests. Keep synthetic answers private. The new helpers only render prompts. Avoid reusing these graded examples for independent comparisons.

- [On failure](chat/README.md#thinking) is an opt-in chat budget based only on a reported failure in a follow-up. Keep the frozen Auto selector intact. The chat helper remains read-only. [Round 20](quality/loop20/README.md) uses a separate library and 12 now-used coding tasks. Keep the adapter out of normal profiles.

- [Round 21](quality/budget21/README.md) keeps 512 reasoning tokens for reported failures. The 256-token comparison lost two earlier solves. Keep the 12 new projects and all replays out of independent tests. Use [supervised corrections](quality/budget21/README.md#try-a-supervised-correction) only with human review.

- [Round 22](quality/probe22/README.md) keeps broader coverage supervised. [Test repair](chat/README.md#test-repair) selects two reviewed outcomes in the browser, one request only. Preserve the independent Thinking selector. Keep the native placement, tracing and expert-only builds isolated. All Round 22 tasks are used.

- [Round 23](quality/norm23/README.md) keeps the private lab opt-in. Preserve idle checks, one guarded turn and restoration. Never combine looping and expert expansion. [Small inputs](quality/search23/README.md) compares user-supplied integer results locally. Do not execute chat answers. Both coding banks and the 12 new projects are used.

### Drafting and answer checks

- [Round 24](jetson/resident24/README.md) allows an opt-in 32K session on idle boost. Keep the per-request router private, maintain the guard and restore the previous service on exit. Separate resident Direct from the 4K lab replay.

- [Round 25](quality/direct25/README.md) keeps automatic drafting. Resident Direct gained two repairs with Off but lost two with Short. Keep all 30 prompts and the six Short repeats outside future independent comparisons.

- [Round 26](quality/accuracy26/README.md) distinguishes startup draft depth from the per-reply proposal cap. The eight selected repairs and six cap checks are used. Score functional results separately from changed text and lookup activity.

- [Check answer](chat/README.md#check-answer) uses an optional second call on the same model with a separate review budget. Always keep the original available. Never treat agreement as a passing test. [Round 27](quality/review27/README.md) uses the earlier 30 and 12 new tasks.

- [Round 28](quality/selective28/README.md) keeps both phase switches isolated. [Review last answer](quality/fallback28/README.md) is manual, one Short pass on the latest unchecked reply. No silent retries or grade-based answer selection.

### Prompt processing and clarification

- [Round 29](quality/adaptive29/README.md) keeps prompt batching opt-in on the updated resident router. This changes the prompt processing schedule for one reply. Keep boost and long-prefix reuse unchanged. Reserve new tasks for confirmation.

- [Round 64](quality/distill64/README.md) keeps automatic conversational distillation experimental. Use fresh synthetic conversations, identical solver guidance and independent answer checks. Test three solver inputs separately. Use the full conversation, the summary, or both together. Report changed requirements and delivery errors separately. All 26 cases and the smoke are used. Run `python3 -B -m unittest discover -s quality/distill64` for changes.

- [Round 65](quality/long65/README.md) keeps automatic evaluator rewrites experimental. Keep the original available. Distinguish evaluator verdicts from repaired requirements and exact solver outcomes. Use fresh cases for all independent comparisons. Run `python3 -B -m unittest discover -s quality/long65` for changes.

- [Round 30](quality/refinement30/README.md) keeps the original question. Automatic rewriting and checklists changed requirements. Use fresh tasks for any clarification trial. For integer comparisons, include [large magnitudes](quality/refinement30/SECONDARY.md) when allowed by the contract.

- [Round 31](quality/clarify31/README.md) tested [Check task](chat/CHECK_TASK.md), now on by default with Short in browser chat. Preserve the original question, separate input and user clarification. Never inject the generated summary as a substitute. Use unseen, less explicit ambiguities for confirmation.

- [Round 32](quality/comparison32/README.md) used 12 public tasks. Keep formatting and behavior separate. [Private drafting](quality/overlap34/README.md) is automatic with browser Check task, standard decoding and batching, and a proposed rule. Drop the rejected branch completely. Only independently prepared, bounded [shared work](chat/CHECK_TASK.md#automatic-component-reuse) may be supplied as untrusted reference under the same confirmed context. Never execute it. Never publish a provisional reply, record it in history or review it before the user confirms a rule.

- [Idle review](quality/IDLE_REVIEW.md) defaults on three seconds after a delivered browser answer or Cline XML completion. Revisit only approved visible work and signals, never rejected drafts or hidden reasoning. Use cancellable Short requests and give foreground traffic priority. The owner accepted a roughly three-second interruption cost in [Round 44](quality/review44/README.md). Preserve the original answer. No automatic execution or edits. Require an explicit action to request a replacement. Keep the [24 fixtures](quality/idle41/README.md), [repair replay](quality/idle42/README.md) and six Round 44 examples out of independent trials.

### Planning and specialist selection

- [Round 45](quality/decomp45/README.md) leaves self-decomposition opt-in for standalone Python tasks. Keep the original request and treat plans as untrusted. Both banks, the reasoning controls, reviews and new example inputs are used. Keep chat defaults unchanged and never execute chat answers.

- [Round 46](quality/plan46/README.md) uses 12 additional single-function tasks, 60 separate feedback examples and 1,008 hidden checks. Keep all out of independent trials. Compare first attempts separately from evidence-based corrections. Keep project replies private and preserve the original task in each solver call.

- [Round 47](quality/adaptive47/README.md) is paused. Reserve the six unrun challenges, keep the original 24 out of independent trials and leave the adaptive CLI experimental.

- [Round 48](quality/design48/README.md) keeps local matching and the revised frontend check. Preserve explicit per-task commands, opt-in editor system defaults, original messages and the raw endpoint. Keep model domain selection experimental and separate from adaptive planning. Reserve unseen tasks for further tests. All Round 48 banks, including [routing](quality/routes48/README.md) and the [challenge search](quality/quiz48/README.md), are used.

- [Round 49](quality/verify49/README.md) keeps model selection explicit with `/auto-design`. Never use files, system prose or tool results as vote inputs. Keep preview local, use one agreed class for the whole task and retain the original alongside any review suggestion. Keep raw inference unchanged. All Round 49 banks are used.

### Project access and editor boundaries

[Workstation project mode](ga1a_os/PROJECT.md) lives in the desktop launcher. Test with `python3 -B -m unittest ga1a_os.test_unified ga1a_os.test_project ga1a_os.test_workspace ga1a_os.test_folder_trust ga1a_os.test_composer ga1a_os.test_undo ga1a_os.test_project_memory ga1a_os.test_doctor ga1a_os.test_setup ga1a_os.test_install_cli` on disposable folders. Preserve the current directory boundary, stale checks and original backups. Trusted folders share selected excerpts and default to automatic saves. Test the red write indicator, remembered `\write` toggle and manual save prompts. Keep session-only sharing and writes manual by default. Verify local file visibility without sharing. Keep client installation separate from the Jetson owner command.

- [Project review](chat/README.md#project-review) is separate and opt-in per checkout. Keep queue data private, monitor only shared tracked sources, invalidate stale evidence and yield to foreground and answer review. Never apply a proposed fix. Use [synthetic queue checks](chat/test_project_review.py) and browser fixtures for changes.

- [Local folders](chat/README.md#local-folders) belong to the browser. Use only selected text plus the visible default root AGENTS.md selection. Keep handles, indexes and unselected paths out of chat. Limit browser writes to explicit project or guidance creation. [Show preview](chat/README.md#html-preview) requires a user click and one-preview permission for supported Three.js CDNs. Test only with hand-written fixtures. Keep the sandbox separate from the authenticated chat.

- [Headless Cline](chat/CLINE.md) uses the opt-in `/ga1a/v1` text endpoint. Preserve raw `/v1`, explicit human decisions and separate browser history. Keep automated live editor tests isolated from private files and restrict any client tools to the synthetic fixture. [Stock comparison](quality/stock35/README.md), [scene reuse](quality/scene38/README.md), [project edits](quality/projects39/README.md) and [component reuse](quality/components40/README.md) are development evidence. Never execute generated scene code.

For [live terminal typing](ga1a_os/LIVE.md), preserve exact matching of the draft, history and thinking budget. Check Ctrl-T during streaming, a one-turn reset and taking over on Enter. Keep [forced continuation](jetson/partial90/README.md) and [verified proposals](jetson/reuse91/README.md) isolated. The eight interrupted cases are used. Never execute generated markup.

For [long stream revisions](chat/STREAM_SECTIONS.md), run `python3 -B -m unittest discover -s quality/stream92` and `python3 -B -m quality.stream92.report`. Keep reuse client-owned, scoped to a single plan and subject to independent prefix and whole-output checks. Never splice Cline tool streams. The [Round 92 fixtures](quality/stream92/README.md) are used.

## Active reference · 20 December 2026

The [ISTA owner](ga1a_os/ISTA_RESIDENT.md) runs 64K Q8 at batch 256. Keep `/model ista32` for temporary 32K FP16 at batch 512. Verify the [Round 144 comparison](jetson/ista144/README.md) with `python3 -B -m unittest discover -s jetson/ista144` and `python3 -B -m jetson.ista144.report`. All 20 repairs and four synthetic projects are used. Check the active owner before replaying a script written for the older service.

The service is enabled, with protected engine port 18094, a private text API and the experiment lock held throughout service. Check `ga1a doctor` and the resident status command first. Do not stop this service or run older trials against an occupied reference board. The previous Qwen4 units are preserved, with the gateway disabled at boot. Restore the actual initial owner after approved trials.

## Original Qwen4 reference · 16 December 2026

The upgraded Jetson runs [boost72](jetson/speed71/README.md) with its [own manifest](jetson/boost72.sha256) and 32K slot. The six-task comparison reached 52.53 generation tokens/s, 49.40 with request overhead. Keep the original boost manifest for the baseline and older trial scripts. Confirm the active profile before testing. Do not substitute a new library under an old checksum. For live headless checks on boost72 use [the dedicated bundle](jetson/speed71/worker.py). Preserve both profiles and restore the initial selection after a trial.

The reference device also has the separately pinned [Round 88 router](jetson/prefix88/README.md) for long, changing terminal drafts. Keep the original r6 library and manifest. Check the loaded router with `ga1a_os.headless status` and the process maps. Port 18094 still selects r6. Run the prefix87 and prefix88 suites for checkpoint work and preserve the exact submission and cancellation checks.

The [reference startup units](ga1a_os/AUTOSTART.md) are enabled and passed a supervised reboot with GA1A 1.4.2. The [1.9 terminal](ga1a_os/LIVE.md) runs independently of Linux login. Preserve the reference keep-loaded and live typing settings. Test both fast and checked replies with synthetic prompts only. Run the full ga1a_os and chat suites for gateway changes. Keep preview text out of saved history and logs. Before isolated trials check the gateway as well as the model. Preserve active sessions. Record and restore any idle gateway stopped for a trial after the model and experiment lock are restored. Leave the separate engine copy dormant.

## Known working baseline · 2026-12-12

- **Launching chat** · [Qwen4.command](Qwen4.command) starts the current Mac helper. Keep `--raw` for the built-in model page and `--no-browser` for tunnel setup. [Jetson Chat](chat/README.md#jetson-chat-over-ssh) rejoins only matching versions by default. Preserve older sessions and test launcher changes with [disposable packages](chat/test_jetson_chat.py).

- **Browser replies** · Since 13 December, ordinary browser answers use up to [16,384 tokens](chat/README.md#keeping-it-fast) including thinking, bounded by remaining context. Preserve separate planning, review, editor and isolated lab limits. Record actual output and cutoffs when comparing to earlier fixed budgets.

- **Device** — Jetson Orin NX 16 GB shared RAM, SM87, JetPack 6.2.2, L4T R36.5.0, CUDA 12.6, NVMe. Verified **MAXN** with a 918 MHz GPU ceiling. MAXN_SUPER requires a different flash configuration. Use `./Qwen4.command --power-status` for a read-only check. Matching GPU masks alone do not qualify a live power switch. See [hardware](HARDWARE.md), [power and recovery](POWER.md) and [bare-metal risks](BARE_METAL.md).
- **Runtime** — [Pinned llama.cpp revision](snapshots/2026-12-12-boost/upstream), [Qwen4-35B-A3B IQ1_M, mapped IQ4_NL PLE and Q8_0 DFlash2 weights](snapshots/2026-12-12-boost/weights.sha256). Q8 DFlash2 depth four, r6 routing, compact sampler, shortlist and [qualified CUDA and template files](jetson/boost.sha256). The raw runtime defaults to thinking off. Read the [limited first-turn guidance](jetson/contracts16/README.md) before changing the template.
- **Profiles** — [boost](jetson/profile.boost) uses one 32,768-token slot, physical batch 1,024 and 512-node CUDA graph chunks. [t7](jetson/profile.t7) restores the previous 32K build at depth three, [wide](jetson/profile.wide) uses T7 at 49,152 tokens with batch 512 and [fast](jetson/profile.fast) restores T6. Check the remembered selection. Historical scripts assume a pre-promotion boost manifest.
- **Reference** — [Round 16 paired measurements](results/2026-12-12/lab-16/confirmation/compare/summary.json) gave boost 51.37 and 47.83 tokens/s on the two development trios, 49.71 combined and 46.91 including request overhead. [Live replay](results/2026-12-12/lab-16/live/live.jsonl) checks deployment. Use fresh tasks for independent validation. Two short cutoffs remain. Timing success alone cannot establish correctness.

Read the [promotion comparison](jetson/round16/README.md) and [independent checks](quality/round16/README.md) before adding more optimization trials. Reserve the [T7 snapshot](snapshots/2026-12-12-boost/README.md) for rollback. The current launcher uses `--t7` to select that inference path.

### Before changing the inference engine

Read the [Build runbook](CODING_RUNBOOK.md), [T7 kernels](dot-experiment/round7/README.md), [draft experiment](jetson/round7/README.md), [round seven procedure](ROUND7.md). Adaptive drafting regressed. Check the [T7 trace and Q4_K trial](jetson/round8/README.md), [verification timeline](jetson/round11/README.md), [shared selector trial](jetson/round12/README.md), [depth-four trials](jetson/five12/README.md), [expert reuse](dot-experiment/group15/README.md), [launch counters](dot-experiment/count15/README.md) and [draft diagnostics](jetson/prefix15/README.md) before optimizing another operator.

## Test locally first

From the Mac project root, run the suite for each changed area. For example, use `python3 -B -m unittest discover -s chat -p 'test_*.py'` for the chat harness. Run the full loop for cross-cutting changes.

```sh
for suite in tests ga1a_os chat index memory portability project_context quality dot-experiment/round7 jetson/tune dot-experiment/round11 dot-experiment/replay jetson/round11 dot-experiment/down12 dot-experiment/verify12 dot-experiment/five12 jetson/round12 jetson/five12 dot-experiment/down13 dot-experiment/verify13 dot-experiment/fused13 jetson/shadow13 dot-experiment/iq13 dot-experiment/reuse13 dot-experiment/q814 dot-experiment/group14 dot-experiment/down14 dot-experiment/group15 dot-experiment/count15 jetson/prefix15 jetson/contracts16 quality/round16 jetson/round16 quality/arrays17 quality/feedback17 quality/repair18 quality/round19 quality/loop20 quality/budget21 quality/probe22 quality/norm23 quality/search23 quality/switch24 quality/direct25 quality/accuracy26 quality/review27 quality/fallback28 quality/selective28 quality/adaptive29 quality/refinement30 quality/clarify31 quality/public32 quality/comparison32 quality/draft33 quality/overlap34 quality/stock35 quality/shared36 quality/scene38 quality/projects39 quality/components40 quality/idle41 quality/idle42 quality/review44 quality/decomp45 quality/plan46 quality/adaptive47 quality/routes48 quality/design48 quality/quiz48 quality/verify49 quality/replay50 quality/calculation51 quality/bench51 quality/loop51 quality/snapshot52 jetson/snapshot52 quality/clients53 quality/client54 quality/switch55 jetson/switch55 quality/cline55 quality/refine56 quality/variants61 quality/repair62 quality/modules63 ga1a_worker quality/projects69 jetson/speed70 dot-experiment/hc70 dot-experiment/down71 dot-experiment/down72 jetson/speed71 quality/distill64 quality/long65 jetson/stock73 quality/tools74 quality/operations77 quality/loading78 quality/arena79 quality/freight80 quality/repeat81 quality/repairs82 dot-experiment/group84 jetson/speed84
do
  python3 -B -m unittest discover -s "$suite" -p 'test_*.py' || exit 1
done
```

- For [Round 94](jetson/speed94/README.md) performance changes, run both speed84 and speed94 suites. Keep the four-row kernel isolated. All fresh functions, choices and passage fixtures from this screen are used.
- For [single document edits](chat/README.md#edit-one-document), run `node chat/check_documents.cjs` with Playwright. Use only disposable synthetic inputs for live tests. Keep HTML inert and preserve the original.
- For UI changes, run `node chat/check_browser.cjs` with Playwright available. It uses a temporary project and mock model by default. Reserve `--live` for an idle, qualified server. The [lab argument](quality/norm23/README.md#browser-checks) runs a real one-turn switch and pauses normal access. For gateway changes put Caddy on PATH and also run `node chat/check_browser.cjs --lan --plain` and `node chat/check_browser.cjs --lan --trial`. Use loopback fixtures. For Cline checks run `python3 -B chat/check_cline.py` with Caddy and Cline CLI 2.14.0. Check the private panel with `node chat/check_cline_review.cjs`. Keep live LAN access opt-in.
- For real workloads, use `python3 -B projects.py list` to discover private aliases and `python3 -B projects.py bench ALIAS` for local search and sizing. [Projects.command](Projects.command) opens registered projects. Preview locally. Keep checkout names, mappings, prompts, excerpts, indexes and notes outside Git. Use synthetic prompts for inference tests. Never submit private source to remote services for testing. Report only aggregate real-project measurements.
- Treat generated code as untrusted. Never execute timing-suite answers. Use the [restricted Mac grader](quality/README.md) only for reviewed synthetic functions. Freeze test cases before comparing modes. Check the reasoning signal without saving reasoning. Report solved tasks, failed constraints, cutoffs and latency separately.

## Run Jetson experiments safely

1. Check the [active owner](ga1a_os/ISTA_RESIDENT.md) before following this older boost72 trial procedure. It requires the original Qwen4 owner and a free trial port. Use key-based `ssh jetson` and `~/qwen4`. Check `ssh jetson '~/qwen4/qwen4 status'`, other jobs, memory, temperature and free space. Keep chat on loopback 8094 through SSH and isolated tests on 18094. Preserve Linux, networking, boot, clocks, power and cooling settings.
2. Save the active profile and verify library hashes. Run one model workload at a time. Stop only idle Qwen4 chat for an isolated trial. Close the experiment lock descriptor when restoring chat (`9>&-`) so it cannot pass to the server. Never interrupt another job. Use a fresh output directory on both machines. The [trial](jetson/round7/trial), [live suite](jetson/round7/live_suite) and [collector](collect_round7.sh) contain historical destinations.
3. Follow [ROUND7.md](ROUND7.md). Launch detached with `nohup`, redirected logs and `</dev/null &`. Use the [one-second guard](jetson/tune/monitor.py) for isolated jobs. It stops the child at ≥75 °C or below 1,200 MiB available RAM. During live checks it guards the client only. Inspect dispatch logs, exit files, loaded libraries and telemetry before proceeding.
4. Check kernel parity, routes and answers before accepting speed gains. Alternate at least three matched baseline/candidate pairs for performance claims. Hold prompts, sampling, token limits and cache conditions fixed. Divide total generated tokens by summed generation seconds. Also record wall time, edit results, peak temperature and minimum available RAM.
5. Restore the prior profile and running state after trials. Verify SSH and, if previously serving, chat health. Promote a change only when it meets the declared criteria. Document regressions and remaining uncertainties.

## Finish the task

Preserve [historical results](results/) and [snapshot hashes](snapshots/2026-12-12-boost/results.sha256). Append dated experiment decisions, settings, evidence paths and failures to [JOURNAL.md](JOURNAL.md). Record each completed trial, including failures, its effect, decision, evidence and next step in [the roadmap](ROADMAP.md). Update [RESULTS.md](RESULTS.md) and this guide when the baseline, priorities or instructions change.

Stage only intended files. Review `git diff --cached`, run `git diff --cached --check` and `python3 -B tools/audit.py`, then commit locally on `main`. The [audit](tools/audit.py) checks staged content. Add `--history` before sharing to include all commits reachable from HEAD. Inspect it manually too. Exclude raw logs, credentials, binaries, weights and private backups. Do not add a remote, push or publish unless explicitly requested. Follow the [release checklist](PRIVACY.md) before distribution.
