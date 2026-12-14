# Round 49 · Choosing a design workflow and checking the answer

14 December 2026 · Orin NX 16 GB · [Plan](PLAN.md) · [Scores](../../results/2026-12-14/lab-49/summary.json) · [Client instructions](../../chat/README.md#design-specialists)

**Model selection helped identify the task more often. The clearest benefit came from checking an answer in a fresh request.** On 16 tightly specified synthetic tasks, the full profiles with model selection produced 10 correct first answers. A separate Short review using the ordinary Check answer wording produced 15 correct review answers. The browser keeps both versions, never automatically substituting the suggestion. The same Qwen4 weights handled both requests. This screen measures text and instruction compliance. No visual output was rendered, assessed for taste or executed.

## Routing

An independent author froze [two sets of eight](bank.py) with two requests per specialist, one mixed request and one unrelated request per split. Two cold 12-token votes used the strict menu from Round 48 with the order reversed on the second. Only matching, valid specialist votes select extra instructions. The [decisions](../../results/2026-12-14/lab-49/choose.json) matched the intended domain 5/8 on development and 8/8 on confirmation versus 4/8 and 4/8 locally. One vote hit its limit and disagreed with the other. Consensus also left two frontend requests general. Both menus agreed on all eight confirmation cases.

## Answers

| Policy | Development /8 | Confirmation /8 | Total /16 | Seconds |
| --- | ---: | ---: | ---: | ---: |
| Direct | 5 | 5 | 10 | 94.73 |
| Current local rules | 6 | 5 | 11 | 89.16 |
| Formatting reminder alone | 7 | 6 | 13 | 83.91 |
| Qwen4 selects full profiles | 4 | 6 | 10 | 164.18 |
| Qwen4 selects shortened profiles | 6 | 4 | 10 | 156.37 |
| Author selects shortened profiles | 7 | 4 | 11 | 103.94 |
| Shortened profiles plus specialist review | 8 | 7 | 15 | 244.70 |
| Full profiles plus specialist review | 7 | 7 | 14 | 245.78 |
| Full profiles plus ordinary review | 7 | 8 | 15 | 263.91 |

Review rows score the second response alone and charge for the full workflow. The solver always sees the original request. Greedy coding, seed 1, cold cache, Short 512 in 3,048 total, reserving up to 24 for voting even in controls. Each review adds Short 512 in 2,560. Identical solver requests were run once and charged to each applicable policy. The [development](../../results/2026-12-14/lab-49/dev.json) and [confirmation](../../results/2026-12-14/lab-49/fresh.json) scorecards use `model` for full profiles, `adaptive` for shortened ones, `assigned` for the author's shortened choice and `review` for specialist review of shortened answers. The [format and ordinary review control](CONTROL.md) and [full-profile review replay](REVIEW.md) are separate. The latter followed first-answer inspection and reused 12 identical proposals. Its result needs independent replication. Times are sums of request durations on these examples.

Full guidance improved one confirmation answer over local but lost two copy answers on development. Shortened guidance improved development yet introduced two confirmation errors. Keep automatic local rules and make model selection optional. A formatting reminder alone also did well, so these data do not establish a broad domain reasoning gain.

For the full profiles, ordinary review recovered three outputs with correct content but unwanted formatting or commentary (rack, motto, region), corrected the label choice on digest and supplied the missing tram correction. It lost no previously exact answer here and still missed locker. The specialist reviewer lost the correct placeholder on stamp. Keep the ordinary wording. Different decoding, accumulated context, command text and clarification can change client behavior. Model agreement does not certify correctness.

## Reproduce offline

From the repository root, run `python3 -B -m unittest discover -s quality/verify49` and `python3 -B -m quality.verify49.summary`. These checks use public hashes and scores. The original model answers remain private. The [batch builder](trial.py) sends only prompt bodies with request identifiers and budgets. [The guarded runner](../decomp45/run) checks the profile, libraries, service and idle slot before and after each batch. Use a new private staging directory per run. The initial plan and control hashes for changed client files refer to commit 9b2d1e2. All of these examples are used.

## HTML and CSS controls

The [literal replay](../../results/2026-12-14/lab-49/literal.json) reused nine earlier tasks. Direct previously passed two. The focused frontend check passed eight and the output reminder seven, including the button label previously damaged. On [eight new snippets](../../results/2026-12-14/lab-49/snippets.json), direct passed four, the focused check five and the reminder seven. The focused check lost a correct direct solution by encoding text that should have displayed a literal entity incorrectly. It failed the [preservation rule](SNIPPETS.md). Keep the automatic bypass of full frontend instructions on these precise snippets. A separate [confirmation plan](FORMAT.md) tests the reminder alone.

On [six further snippets](../../results/2026-12-14/lab-49/format.json), the reminder passed all six versus two direct. All four gains were presentation fixes. Across the eight and six new snippets the control reminder scored 13/14 versus 6/14 direct, with no direct success lost. The last six alone are independent confirmation for the decision to use the reminder. Apply it in browser and editor clients only where the local matcher would already have bypassed frontend for an exact snippet. Keep explicit commands authoritative.

## Live delivery

The [integration screen](LIVE.md) uses different tasks from the earlier comparisons. The browser tests include Check task, Short and an optional Short review. The editor tests use a system default and a single answer. The command or header remains visible to the model. Original answers remain in history. These are synthetic text checks with the production helper code at 346d755, with no actual browser code execution on model content.


On the [six live tasks](../../results/2026-12-14/lab-49/live.json), local routing and model selection each matched three intended routes. First answers passed five locally and four with model selection. Both missed an elevation calculation. On a captions task, model selection identified wording correctly but the subsequent planner asked for clarification. The normal local path answered it. One local browser review dropped a correct bookmark finding. The original remained intact. This small test shows why the model chooser stays optional and suggestions should be checked. It includes no blind visual review or claim of broad intelligence gains.

A [final delivery replay](../../results/2026-12-14/lab-49/delivery.json) checked the automatic reminder through both helpers on four of the six used snippets. All four received the reminder once and passed. Each used the normal planner and one answer, with no additional call. No private answer was uploaded.

The [12 guarded batches](../../results/2026-12-14/lab-49/guards.json) used 231 model calls. The hottest sample was 49.75 °C and the lowest available memory was 2,000 MiB. The same service remained healthy and idle after the run. One classification hit its cap. A browser planner paused once. Both count as failures in their respective checks.
