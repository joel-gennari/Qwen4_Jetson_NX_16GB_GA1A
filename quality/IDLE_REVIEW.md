# Review answers while idle

**On by default in [browser chat](../chat/README.md#idle-review) and [Cline](../chat/CLINE.md#idle-review).** After three quiet seconds, the Jetson reconsiders the last completed task. New work takes priority. [Round 44](review44/README.md) records the live tests and limits.

## How the review works

1. The helper gathers the original request, confirmed decisions, approved context, visible actions and final answer. The Check task plan, visible warnings, TODOs, diagnostics and [local checks](idle41/README.md) are leads. No hidden reasoning or discarded draft enters the review.
2. Qwen scans for missed requirements, caller regressions and assumptions. Each review can probe up to 20 distinct leads in batches of four. Even a quiet scan gets a counterexample pass. An overflow is reported.
3. Qwen traces the proposed solution against a concrete input or event sequence. A warning needs a quoted requirement and solution excerpt, a predicted result and a different expected result. Another pass challenges that mismatch, considers a nearby passing example and proposes a targeted correction with a regression check. Quotes are matched to the supplied text. The same model can still be wrong on both passes.
4. Findings remain separate from the answer. Browser users can ask for one targeted replacement. Cline users can copy a follow-up. The assistant never executes generated code or applies a change during review.

[Model requests](../chat/review_transport.py) use Short thinking (up to 512 reasoning tokens within 2,560 total), greedy sampling and shared prompt prefixes. A complete review uses 2–11 calls, often three. The job expires after ten minutes. If the slot is busy, the full context will not fit, or output is incomplete, the review may be unavailable. Local evidence can still appear. Verify results yourself.

## Cline and browser checks

The [integration suite](../chat/check_cline.py) uses real Cline CLI 2.14.0 with a scripted model and a temporary file. A YAML contract violation generated a warning in the private panel with answer thinking on and off. Each case used three foreground requests plus three review requests. Disabling review removed the three extra calls. Raw API traffic did not trigger a review. The VS Code extension has not had the same end-to-end test.

[Browser tests](../chat/check_browser.cjs) cover JavaScript evidence, correction, stopping and the help button. [Transport tests](../chat/test_review_session.py) interrupt before headers and during streaming. [Gateway tests](../chat/test_lan.py) exercise raw API preemption and authentication. Use one gateway. A direct model connection or separate helper can bypass cancellation.

## Earlier results

[Round 41](idle41/README.md) tested only local Python and JSON checks. [Round 42](idle42/README.md) evaluated supervised Short corrections on eight JSON replies. [Round 43](../JOURNAL.md) added the Cline panel and the three-second timer. These trials predate automatic model review.

## Original proposal

The original design and promotion criteria below are historical. Round 44 supersedes the timing and scheduling policy. Independent testing of verified fixes per hour remains open.

Can Qwen find a missed bug while the user reads the answer, without slowing their next request? Start with a read-only browser assistant. Keep the feature off by default.

[Targeted Short repairs](IMPROVING.md#two-file-repairs-on-boost) raised complete fixes from 22/52 to 36/52. Measured time rose from 268 to 801 seconds. Nine of the remaining 16 misses passed the visible checks. [Small-input search](search23/README.md#measured-result) found one such bug in a set of 12 projects and enabled one extra fix. A [second opinion](review27/README.md) also broke a working answer. Spend idle time looking for evidence and leave the original intact.

## From concern to finding

1. **Collect during the task.** Flag a missing caller, a changed return type or an untested boundary using the request, confirmed decisions, approved context, visible answer and supplied diagnostics. Let the user flag a passage too. Preserve the original prompt and output format. Exclude hidden reasoning, unsent text and provisional drafts. Surface known failures immediately. Activate the queue only after the final reply.
2. **Rank by consequence and testability.** Merge duplicates by symbol and rule. High includes a likely broken caller or lost data. Medium includes a plausible edge case with a cheap check. Low includes style or speculative improvements. Within a tier prefer the cheapest decisive check. Keep up to 20 items, inspect one per reply in the pilot and leave low priorities quiet.
3. **Keep the queue private.** On opt-in, store only opaque project, session and turn IDs, content fingerprints, check type, priority, state and expiry in an owner-only file outside Git on the helper host. Keep details in memory, separate from [saved notes](../memory/README.md). Recheck the answer and relevant working files before displaying results. Drop stale jobs on edits, a new turn, reset, disconnect, restart or ten minutes of age.

| Concern | First check | What the user sees |
| --- | --- | --- |
| A helper now returns an empty list | Use [exact symbol search](../index/README.md) locally to inspect an approved caller that tests for `None`. | The conflicting lines and the input that distinguishes the behaviors. |
| A calculation may round incorrectly | Compare a tie and a one-unit increase near a [precision boundary](refinement30/SECONDARY.md) if allowed. Use a trusted reference and supplied actual results. | Expected and observed values, or a proposed test if results are missing. |
| A web form may submit twice | Inspect event bindings. In a later supervised client trial, replay a double click with a delayed response in a disposable fixture and count mock requests. | A reproducible sequence and request count. A screenshot alone cannot establish this. |
| A requirement is ambiguous | Compare the original request, user clarification and approved project decisions. | One question for the user. Never infer a product decision from model agreement. |

Start with existing permissions. [Small inputs](../chat/README.md#small-inputs) compares supplied results. Chat cannot run code or edit files. Keep new excerpts local until approved. Later, an editor could share selected type errors, test results or browser traces. When a failure is demonstrated, offer [Test repair](../chat/README.md#test-repair) with the failure and a passing comparison. Allow one user-requested Short correction, then recheck the affected function and callers. Stop on repeated failure. A different answer alone is inconclusive.

## Protect the next request

Show a light bulb beside the answer with **Queued**, **Checking**, **Finding available** or **Inconclusive**, plus Stop and Dismiss. Poll by turn ID through the authenticated browser API. Keep findings separate from history. For [Cline](../chat/CLINE.md), a tool call can end a stream mid-task. Wait for explicit task completion and use a separate authenticated status panel in a future client. Leave existing completion streams and raw API responses unchanged.

Start with local checks after 15 quiet seconds in a controlled single-client session. Skip work if another job, decision or draft is pending, or idleness is unknown. Cancel on new activity. Never hold the [chat request lock](../chat/server.py) during background work.

Before using the Jetson for background checks, demonstrate priority across browser, editor and [direct API traffic](../chat/Caddyfile.template). These routes do not share a lock. If any route can bypass scheduling, keep model work manual. Verify actual slot release during both prompt processing and generation. A cancelled request can still displace a long cached prompt.

Once scheduling passes, allow one cancellable Short request on unchanged boost under the [normal guard](../AGENTS.md#run-jetson-experiments-safely). Give Qwen the original contract, selected concern and relevant approved evidence. Ask for the smallest input that could disprove the answer and the rule it would violate. Check that prediction independently. If two candidate solutions disagree, show the distinguishing case. Without a trusted expected result, label it an open question. Stop after one pass.

## Decide whether to continue

Freeze 24 unseen synthetic two-file tasks, visible checks, independent grades, idle gaps and interruptions. Replay identical first answers with current manual review and with the ranked local check available. Test the added model request separately against local checks alone. Match the supervised repair budget and count human time. Use the [restricted grader](README.md) only for reviewed synthetic functions. Keep hidden grades out of selection. Score the chosen patch once, including its caller.

Track first-pass and final solves, new bugs found, false alerts, missed bugs, regressions, format failures, cutoffs and time to a verified fix. Include cancelled work and grading in costs. Report occupied slot time and cache loss separately. Interrupt with short and long cached follow-ups across all routes in matched pairs.

Advance only with higher verified fixes per elapsed hour, no lost solves, no rejected foreground requests and at most one second added to first visible text on every interrupted pair. Otherwise disable the worker, clear its queue and retain manual [Review last answer](../chat/README.md#check-answer).
