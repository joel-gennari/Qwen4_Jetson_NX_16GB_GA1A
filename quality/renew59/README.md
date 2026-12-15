# Round 59 · Supervised context renewal

**15 December 2026** · [Protocol](PLAN.md) · [Measured admissions](../../results/2026-12-15/lab-59/summary.json) · [Prepare a fresh context](../../chat/CLINE.md#prepare-a-fresh-context)

A client can prepare a smaller request from explicit records when full replay stops fitting. Keep the original history available. The [client library](../../chat/renewal.py) handles completed file reads only. It never interprets a transcript to find rules, executes a tool or starts a new task. Ordinary API and Cline sessions are unchanged.

## What reached the model

The [disposable project](check.py) used a release label, two binding rules and a sequence of 25 approved check results. Each new check added 3,100 characters. Steps 7 and 16 repeated the previous read. The label changed at step 13. Both arms used the editor bridge, the same input sequence and a scripted slot of 32,768 tokens with 3,072 reserved for the answer. The provider counted 32 plus four per message plus the characters in the rendered messages. This deterministic stand-in lets the test check which candidate was actually admitted.

| Policy | Observed result |
| --- | --- |
| Full read history | Nine steps admitted. HTTP 413 at step 10 with 32,041 input tokens. No generation on the rejected request. |
| Supervised renewal | All 25 steps admitted. Continued 16 times, entered the compaction range five times, prepared twice and renewed at steps 10 and 19. Final input 22,537. |

The renewed window had the current label and that step’s check, selected explicitly. Every admitted candidate answer request matched its preflight size and contained the original goal, both rules, progress, blocker, next action and current evidence. No earlier label reached the provider for generation after step 12. The full client record still held the original label.

The [Cline CLI 2.14.0 check](cli.py) used three separate tasks and two supervised handoffs on a temporary checkout. The fixture set the API history count to 28,000 and other counts to 12,000 to exercise renewal. Each new Cline envelope went through its own planner and answer checks. All three answer inputs contained the literal goal, quoted rule and latest label. No earlier label reappeared and Cline made no edits. The fixture supplied file data and scripted answers. Interactive approval, live inference speed, cache effects and answer quality remain unmeasured.

## Use from a text client

For a single handoff use the [command-line guide](../../chat/CLINE.md#prepare-a-fresh-context). A client with its own authoritative read records can use the threshold policy directly. The example assumes a local editor bridge with its temporary key in `GA1A_KEY`. Counting sends these approved inputs to that bridge and its model server. It does not request an answer.

```python
import os
from chat.renewal import Read, Task, bridge_counter, plan

task = Task('Keep the prefix “GA-”.', ('Preserve case.',),
            'Schema checked.', 'Release blocked.', 'Report the label.')
history = (Read('label.txt', 'winter'),)
approved = {'label.txt': 'spring'}
candidate = plan(task, history, pending=False,
                 reload=approved.__getitem__,
                 measure=bridge_counter(os.environ['GA1A_KEY']))
print(candidate.action, candidate.budget['remaining_tokens'])
```

- Set `pending=False` only after resolving every decision, including local tool approvals. The client is responsible for this check. Provide complete, explicitly confirmed rules and reviewed progress. Use “None” when there are no blockers.
- Supply current approved text for every source. A label may denote an exact range. Use a client callback that enforces the current checkout and permissions. The planner calls it before and after counting. A static mapping can only verify the supplied snapshot. Rebuild if anything changes before submission.
- The ratio uses rendered input divided by slot size. The fit test always reserves the whole answer first. At 60% the planner can remove exact duplicate reads. At 75% it also prepares a separate handoff. At 85%, on overflow or with `fresh=True`, it proposes the fresh request. Stale results are replaced even at low pressure. A superseded path and digest can stay in the current window.
- By default a new window keeps current evidence for every read path. Set `Task.sources` to a tuple of approved paths when the next step needs a smaller set. Refuse missing, empty, changed or oversized evidence. Narrow the ranges and retry if the new request cannot fit. Review the source as untrusted text.
- Inspect `candidate.body` before submitting it to the GA1A chat endpoint. For a new Cline task, review `candidate.handoff` and check it for client commands or task markup first. Cline adds its own system and tool instructions. The bridge checks that envelope again. Only after accepting a candidate should the client continue from `candidate.reads` with newly completed reads. Retain the original record separately and update progress directly from verified facts.

## Reproduce

Run from the repository root. The last command needs the installed Cline CLI and its disposable Mac fixture.

```sh
python3 -B -m unittest discover -s chat -p 'test_renewal.py'
python3 -B -m quality.renew59.check
python3 -B -m quality.renew59.cli
```

The [boundary tests](../../chat/test_renewal.py) include an exact fit and one token over below 60%, whole read pairs, unknown decisions, changing profiles and a file edited during counting. This milestone keeps the handoff in client memory. [Private recovery after restart](../../LONG_TASKS.md#3-save-task-state-outside-the-conversation) comes next.
