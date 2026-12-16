# Working on large projects with limited RAM

**Design and implementation status · 15 December 2026 · [Roadmap](ROADMAP.md#harness-priorities)**

Give GA1A one goal and let it work across as many context windows and restarts as the job needs. A larger project should require more steps and disk space while the active work still fits the Jetson's 16 GB of shared CPU and GPU memory. The user should be able to inspect, pause, resume or cancel the job without reconstructing it from chat.

Build and measure the [headless API and Cline](chat/CLINE.md) first. Keep the browser as an optional interface. Keep the full client request after the [history trials](quality/refine56/README.md). The [supervised renewal client](quality/renew59/README.md) can prepare a new context from explicit records. The [progress command](chat/PROGRESS.md) saves reviewed steps between sessions. The [independent worker](ga1a_worker/README.md) uses a separate approved plan and an isolated working copy. It can reconcile interrupted changes and continue across process restarts. Automatic conversation switching remains experimental.

## Where work stops today

| Boundary | What to diagnose |
| --- | --- |
| [Boost](jetson/profile.boost) | One 32,768-token slot holds the instructions, tools, conversation, excerpts, tool results and the next reply. [Wide](jetson/profile.wide) gives 49,152 tokens on a different profile. Either window can fill. |
| [Browser](chat/README.md#keeping-it-fast) | A reply can use up to 16,384 tokens including thinking. The helper preserves history and refuses a new turn with fewer than 3,072 tokens free with thinking or 2,048 with it off. |
| [Cline](chat/CLINE.md) | The tested CLI assumed 128K. Check both Plan and Act against the active server. One [fixture](chat/CLINE.md#what-has-been-tested) used 11,596 fresh tokens on its first answer request. The [bridge](chat/editor.py) caps each reply at 3,072 including up to 512 for Short thinking. A tool call can end mid-edit even with space left in the window. |
| Waiting for input or service | Distinguish an approval, a pending or expired clarification, a busy request, a timeout and an interrupted stream. A pending editor decision expires after ten minutes. The bridge's 480-second network timeout applies to upstream I/O. Neither sets a lifetime for the job. |
| Session lifetime | Cline owns the conversation, tools and workspace on its host. The [isolated launcher](chat/cline_session.py) discards its temporary profile on exit. [Named saves](chat/CLINE.md#save-and-resume-cline-tasks) can retain task data for a supervised restart. Keys, approvals and pending decisions expire. Keeping inference online cannot continue a job after that client exits. |

Record the actual stop reason, active profile, token counts and remaining allowance before choosing a remedy. The 128K mismatch is a candidate explanation for past interruptions. We have no trace tying it to a particular incident.

## Seven milestones

Use disposable synthetic projects and scripted tools first. Each milestone has a check that can fail independently.

### 1. Account for every request

**Implemented · Round 57 · 15 December 2026.** [Measure a candidate answer](chat/CLINE.md#check-context-before-a-long-request) or [inspect a completed request](chat/CLINE.md#see-what-stopped-a-request). Before each generation the editor bridge checks the fully rendered prompt against the active slot and reserves output once, including thinking. A large tool result can stop a request before generation. The client keeps the task and can ask for a smaller file range. The next milestone covers supervised renewal.

**Local acceptance test.** The [scripted provider](chat/test_request_usage.py) reported a 32,768-token window while both text and Cline envelopes claimed 128K. With 3,072 reserved, 29,695 and 29,696 input tokens fit. At 29,697 the bridge returned 413 without generating. The planner similarly accepted 32,000 and rejected 32,001 with 768 reserved. Checks covered cutoffs, busy and stale decisions, reuse of confirmed work, corrected inputs, missing usage and review overflow. An oversized correction kept the decision open.

The [installed Cline CLI fixture](chat/check_cline.py) exercised a disposable file read, both answer profiles and three review calls with scripted responses through loopback HTTPS. The API and private panel reported the same counts. [Panel tests](chat/check_cline_review.cjs) checked overflow instructions on a narrow screen. Token counts were supplied by the test provider. Neither live counting overhead nor VS Code approvals were measured.

### 2. Renew context before it fills

**Implemented for supervised clients · Round 59 · 15 December 2026.** [Prepare a fresh context](chat/CLINE.md#prepare-a-fresh-context) or use the [Python client](quality/renew59/README.md#use-from-a-text-client) to compare these thresholds with the rendered input. The client keeps the original record. No history changes until a human accepts the proposal. An exact fit check including the reserved answer takes precedence even when one incoming result skips several thresholds.

| Share of the window in use | Proposed action |
| --- | --- |
| Below 60% | Continue with focused retrieval. |
| 60–75% | Remove exact duplicate reads. Refresh stale excerpts at any pressure and keep path and digest references in the active window. |
| 75–85% | Prepare a short handoff with the objective, constraints, verified progress, blockers and next step. |
| At 85% or earlier if necessary | Prepare a fresh request with current evidence for review. Keep the handoff in client memory. |

Keep the original request and confirmed rules available verbatim. Rebuild from authoritative records each time. A summary can omit a constraint or carry forward a wrong assumption. Preserve tool calls with their results and resolve pending human decisions before changing the history needed to confirm them.

**Local acceptance test.** [Full replay](results/2026-12-15/lab-59/summary.json) stopped at step 10. The supervised client renewed at steps 10 and 19, admitted all 25 steps and retained the first-turn rule and current label after a change at step 13. [Cline CLI](quality/renew59/cli.py) accepted two scripted handoffs as distinct new tasks. The tests used scripted counts and answers. These thresholds remain opt-in. No claim about their effect on live quality or speed.

### 3. Save task state outside the conversation

**Implemented for supervised tasks · Round 60 · 15 December 2026.** [Save a private checkpoint](chat/PROGRESS.md) from explicit records between steps. On restart, verify the checkout and inspect the next action. A changed workspace requires a new review. Keep the record outside Git under the [privacy rules](PRIVACY.md). The handoff includes only the goal, rules, verified progress, blockers, next step and selected current excerpts.

| Information | How to use it |
| --- | --- |
| Working context | Current step, selected code, relevant checks and space for the answer. Rebuild on demand. |
| Project decisions | Read [explicitly approved notes](memory/README.md). Job summaries never become standing rules automatically. |
| Task progress | Persist the original goal, constraints, dependencies, completed steps, blockers and next action. |
| Research | Store file and symbol references with revision or content hashes. Refresh stale findings using [focused retrieval](project_context/README.md). |
| Failed attempts | Record the approach, observed failure and what new evidence would justify a retry. |
| Execution history | Keep action status, workspace revision, check results and recovery points. Exclude credentials, hidden reasoning and rejected drafts. |

**Local acceptance test.** The [recovery fixture](quality/progress60/README.md) recovered the last complete save across two process restarts, including one interrupted replacement. A separate clone, a new revision, an edited file and a stale update failed their checks. Each task retains its latest complete record only. Remove obsolete checkpoints with `forget`. Recovery of an interrupted action belongs to [milestone 6](#6-verify-changes-and-recover-safely).

### 4. Break the goal into verifiable steps

**Implemented for supervised tasks · Round 63 · 15 December 2026.** A [checkpoint plan](chat/PROGRESS.md#plan-across-modules) records workflows, file sets, prerequisites and check results. A reviewed refresh reopens affected stages. The helper never performs an edit or test. Check names and outcomes come from the operator.

For a whole-application refactor, first map dependencies and establish baseline checks. Split work by behaviour and callers. Choose a workflow for each ready step, retrieve just its files and include a final integration check. A blocked step can wait while independent work proceeds.

**Example handoff** for a synthetic refactor

| Field | Saved value |
| --- | --- |
| Goal and constraints | Extract validation without changing the public API or database schema. |
| Verified | Authentication checks and unchanged caller tests passed at the recorded revision. |
| Blocked | Moving session handling created a circular import. Investigate dependencies before retrying. |
| Next | Inspect payment validation and its checkout caller. Compare both against existing contract tests. |

**Local acceptance test.** The [disposable refactor](quality/modules63/README.md) refused a booking handoff until its weight and label prerequisites passed. A label regression kept the job open after all module checks passed. Reviewing the correction reopened the affected checks and preserved the independent work. Only a complete integration pass finished the plan. Repeated API and Cline requests used the current source. Use the [single-line option](chat/CLINE.md#preserve-multiline-handoffs) with the tested CLI to avoid losing indentation.

### 5. Detect stalled work

**Round 66 · 15 December 2026.** [Stall detection](quality/stall66/README.md) stopped a repeated proposal after two attempts and one write, versus four writes under a cap alone. Independent work and a later evidence-based correction passed. Reconcile pending attempts before resuming.

**Round 82 · 16 December 2026.** [Thinking on the first verified repair](quality/repairs82/README.md) passed 9/12 Python tasks. Waiting for a repeated failure recovered two of three eligible cases after six initial passes. The [default](ga1a_worker/README.md#thinking-after-a-verified-failure) now increases Off to 512 after a trusted rejection on new steps with at least 2,048 total tokens and no explicit retry policy. Keep regression checks on every attempt.

**Round 81 · 16 December 2026.** For steps with a trusted verifier, [one optional higher thinking budget](ga1a_worker/README.md#one-higher-thinking-budget-on-a-repeated-failure) can recover a repeated check on distinct proposals. In a [game repair test](quality/repeat81/README.md) the worker corrected a missed collision check automatically. Exact duplicates still stop. Keep recovery inside the agreed step and job limits.

Compare the failing check, attempted change and new evidence across attempts. On repeated identical failure, stop retrying that approach. Gather missing evidence, split the step or ask for a decision. Honour user limits and cancellation. Report what remains blocked if no productive work is available.

**Check** a scripted loop that repeats the same failed change with different wording. It must stop or change strategy within the declared retry budget.

### 6. Verify changes and recover safely

**Round 67 · 15 December 2026.** [Recovery checks](quality/recovery67/README.md) reconciled a process exit after an edit and another during rollback without duplicate writes. A failed regression blocked verification and a manual edit caused a conflict. Keep approved actions separate from recovery.

Record intended actions before execution and reconcile them with actual files and test results after an interruption. Distinguish proposed, applied and verified changes. In an approved isolated workspace, preserve a last verified revision and inspect differences before recovery. Never overwrite unrelated edits or blindly repeat a side effect. Keep normal chat read-only and retain explicit permissions for writes and commands.

**Check** an interruption after an edit but before its result is saved, a failing regression and a concurrent user edit. Resume without duplicate actions, false completion or lost user changes.

### 7. Run independently of the editor

**Round 69 · 15 December 2026.** [Two live six-step jobs](quality/projects69/README.md) passed 20/20 independent application checks across worker restarts. All 12 JSON edits passed on the first attempt. The scripted controls caught a deliberately incorrect completion in each job. Keep independent checks and test more substantial source changes next.

**Round 68 · 15 December 2026.** [Independent worker](ga1a_worker/README.md) retained approvals across restarts. The [40-step scripted chain and live checks](quality/worker68live/README.md) passed. A live three-file plan finished after restart in 13.03 s. Six longer edits averaged 37.53 generation tokens/s. Keep explicit scopes and review by default. Next test larger held-out projects with independent behavioural checks.

Run the [opt-in worker](ga1a_worker/README.md) on the host with the isolated working copy. Each new request uses the original goal, applicable constraints and current approved files. The private queue persists independently of the terminal that submitted the plan. An unapproved proposal stays pending across disconnects. Foreground use has priority when the slot is already occupied.

**Check independence** by disconnecting the client mid-task, restarting the worker and reconnecting to inspect progress. Test pause and cancellation separately. Confirm progress survives, no approval is bypassed and foreground chat remains available. Review [service changes](ROADMAP.md#discussion-required) before any deployment.

## How to judge the result

Compare the same fresh synthetic refactor under the current harness and the proposed workflow at fixed model, profile and task criteria. Increase total work across successive trials while keeping the 32K window. Include interruptions and failed attempts in elapsed time.

- Measure completed projects, first-pass solves, [verified fixes per hour](quality/IMPROVING.md), regressions and time waiting for decisions.
- Count renewals, forgotten constraints, stale reads, repeated failures, successful resumes and duplicated actions.
- Track peak working memory, minimum available shared RAM, swap, disk growth and foreground delay. Check for memory growth as completed steps accumulate.

Success means finishing the agreed work across windows within the device budget, preserving user changes and recovering from interruption. A long run with no verified progress fails. Keep the current supervised path available for rollback.
