# Review answers while idle

**On by default · 13 December 2026.** [Browser chat](../chat/README.md#idle-review) and the [Cline bridge](../chat/CLINE.md#idle-review) check the latest completed answer after three quiet seconds. A new request invalidates that client's job. A model review always requires a user action.

[Round 41](idle41/README.md) caught 12 of 16 planted faults after a parser fix. [Round 42](idle42/README.md) found that a supervised Short review could correct all four flagged JSON examples, but the detector missed five earlier project errors. Treat a warning as evidence to investigate. Silence cannot establish correctness.

## Cline and browser checks

Round 43 tested whether enabling the local check would add model calls, interfere with tool use or surface stale results. We required the same response and model requests with review on and off, a warning only on the final reply and no stale notification after cancellation. The fallback is to switch it off. The Jetson was unchanged.

[Real Cline CLI 2.14.0](../chat/check_cline.py) read one temporary file through loopback HTTPS. A scripted model returned its marker in plain text when GA1A tasks required JSON. Each GA1A path returned the same marker and made exactly three model requests, including Check task. The file read triggered no warning. The [private panel](../chat/cline_review.html) received only a finding after delivery.

| Route | Answer thinking | Idle review | Reasoning budgets | Result |
| --- | --- | --- | --- | --- |
| Raw | Client controlled | Bypassed | Client controlled | No check |
| GA1A | Short | Off | 256, 512, 512 | No check |
| GA1A | Short | On | 256, 512, 512 | JSON warning |
| GA1A | Off | On | 256, 0, 0 | JSON warning |

[Cancellation tests](../chat/test_cline_review.py) stopped a queued job and interrupted a blocked check without waiting for it or publishing its result. [Browser tests](../chat/check_browser.cjs) covered the default, opt-out, typing, timing and a user-requested correction. [Panel checks](../chat/check_cline_review.cjs) covered authentication, mobile width, copying, reload and clearing. The [gateway checks](../chat/test_lan.py) verify that the review key stays separate from chat and model access.

These checks exercise integration with synthetic replies. They do not measure model accuracy or the VS Code extension itself. Keep inference manual. Test an isolated extension session and fresh caller diagnostics next.

## Original proposal

The following is the original plan. The three-second default above replaces the proposed 15-second opt-in. Ranked concerns and cross-client model scheduling remain future work.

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
