# Round 63 · Planning a change across modules

**15 December 2026** · [Plan](PLAN.md) · [Disposable project](check.py) · [Recorded outcome](../../results/2026-12-15/lab-63/summary.json) · [Use a plan](../../chat/PROGRESS.md#plan-across-modules)

GA1A kept booking on hold when its weight calculation was blocked. Work on parcel labels could proceed. The project stayed open after all three module checks passed because the first application test exposed a regression.

| Test | Observation |
| --- | --- |
| Free-text checkpoint | A dependency written as prose allowed a booking handoff while weight was blocked. The operator had to enforce the order. |
| Structured plan | Baseline was the only ready stage at creation. A simulated denied read left weight blocked. Booking could neither start nor record success. Label was ready. |
| Handoffs | Both the headless API and two fresh Cline tasks received the original goal, rule, selected workflow, checks and current excerpts. No tested obsolete or unrelated source body appeared. |
| Edit and restart | Each of 15 checkpoint generations was resumed in a new process. Unreviewed edits, an old excerpt and an obsolete writer were rejected. |
| Integration | The label for `47` passed. The booking test for `007` lost its leading zeroes. Neither local success nor a partial application result completed the plan. |
| Repair | Reviewing the fixed label invalidated label, booking and integration. The baseline and independent weight result survived. Rechecking the affected stages and both application checks completed the project. |

## A failure during the Cline trial

The initial CLI run flattened the newlines and indentation in the label source and next-step instructions. The same handoff through the text API was intact. We retained the exact-text assertion. With the [opt-in single-line handoff](../../chat/CLINE.md#preserve-multiline-handoffs), the editor bridge restored the original text before the model received it. The repeated CLI run passed both tasks. This check covers the tested CLI version and loopback bridge only.

## Reproduce

Run from the repository root. The first command exercises the checkpoint and headless API. The second adds Cline CLI 2.14.0 under the existing macOS sandbox with a temporary profile, project and local-only provider.

```sh
python3 -B -m quality.modules63.check
python3 -B -m quality.modules63.check --cline
```

The test uses fixed, hand-written source changes and executes only the fixture checks. Cline and the API receive scripted replies. The provider advertises a 32,768-token window and reports a fixed input count. It measures neither live IQ1_M quality nor inference speed. A missing excerpt simulates a denied read. No approval was granted by the planner. Human judgement still determines whether a check was meaningful and passed. Autonomous editing, recovery after an interrupted action and stall detection remain untested here.
