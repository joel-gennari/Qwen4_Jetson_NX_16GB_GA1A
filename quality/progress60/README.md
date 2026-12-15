# Round 60 · Can a task survive an interrupted save?

**15 December 2026** · [Plan](PLAN.md) · [Recovery checks](check.py) · [Results](../../results/2026-12-15/lab-60/summary.json) · [Command guide](../../chat/PROGRESS.md)

Both restarts recovered the same completed save. Use [private checkpoints](../../chat/PROGRESS.md) for reviewed progress between steps. Keep a [named Cline session](../../chat/CLINE.md#save-and-resume-cline-tasks) separately if you need the conversation.

## What we tested

Each command ran in a separate process against disposable Git projects and a temporary home directory. A Python audit hook in the test writer sent itself SIGKILL at the rename event. The temporary file already contained the new step, but the previous record still occupied the destination. The next reader had to recover the complete first record without assistance from the writer.

| Scenario | Observed result |
| --- | --- |
| Normal save and restart | Recovered the goal, literal rule, dependencies, completed steps, checks, blocker, failed attempt, source reference and next action. |
| Interrupted replacement and restart | Recovered the same generation and contents. No part of the interrupted step reached the handoff. |
| Separate clone of the same commit | Both resume and inspection refused the task. |
| Handoff | Pending approval and stale text blocked reuse. Fresh approved text reached the [handoff command](../../chat/handoff.py) with the original rule. The scripted bridge counted once and generated no answer. |
| New commit with identical files | Resume stopped. An explicit replacement after review advanced the generation. A writer using the old generation was refused. |
| Edited tracked file | Resume and handoff stopped. The edit survived. |
| Storage and deletion | Checked owner-only permissions and absence of the synthetic source value in stored files. Forgetting the task removed its contents. |

Run both checks from the GA1A root with Python and Git on a supported POSIX host.

```sh
python3 -B -m quality.progress60.check
python3 -B -m unittest discover -s chat -p 'test_progress.py'
```

The [unit tests](../../chat/test_progress.py) cover validation, checkout changes and retention separately. The interruption test covers a stopped process during checkpoint replacement. Power loss, automatic resumption of a running command and recovery from partial project edits remain untested. No model quality, inference speed or device changes were involved.
