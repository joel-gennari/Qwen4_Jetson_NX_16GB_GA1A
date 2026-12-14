# Round 55 · Cline resumption and history boundaries

[Trial plan](PLAN.md) · [Local check](check.py) · [Selector](../../chat/history55.py) · [Cline guide](../../chat/CLINE.md)

**Decision for 15 December 2026.** Keep the Cline request intact. In this CLI configuration, unrelated prompts were appended to a previous file result. Dropping that message would also remove the latest request. Across five restarts the saved UI showed each prior completion, but the next API request contained none of the distinctive prior answer markers. A model cannot reliably reconstruct a missing explanation just from the full API request.

## Observations

One installed Cline CLI 2.14.0 task, two synthetic file reads, five restarts with the same task ID, eight provider requests. The scripted peer supplied the two read instructions and six marked completions. The first two requests handled file reads. The table measures each subsequent request and the local UI record immediately after its answer. Counts include only text content encoded as UTF-8, including system instructions. File sizes, timestamps and client metadata can change byte totals across runs.

| Turn | User prompts present | Earlier answer markers sent | Answers in saved UI | Full bytes | Selected bytes |
| --- | ---: | ---: | ---: | ---: | ---: |
| Main task after both reads | 1 | 0 | 1 | 58,459 | 58,459 |
| Side question | 2 | 0 | 2 | 65,312 | 65,312 |
| Side follow-up | 3 | 0 | 3 | 67,684 | 67,684 |
| Main return | 4 | 0 | 4 | 70,102 | 70,102 |
| Side return | 5 | 0 | 5 | 72,505 | 72,505 |
| Main after source change | 6 | 0 | 6 | 74,904 | 74,904 |

Each of the six requests contained a system message, the opening task, two read actions and two user messages carrying their results. Each restart appended the new prompt in a `<user_message>` block to the last result. The selector preserved every message in all eight requests. No context savings or successful automatic switching in this client. The first development assertion expected only one completion event. Cline replayed earlier events on restart, so the check now compares the latest completion and separately counts saved UI markers.

After the test driver changed the second file, the old value remained in the API request. Comparing fixture hashes supplied the selector’s stale flag and prevented a reuse claim. This check requires the client's view of the filesystem. A remote bridge cannot establish file freshness from a transcript alone. Separate project mismatch, task ID mismatch and pending-decision controls all retained the supplied request. These controls only test selection. Session access and authorization remain the client's responsibility.

For future work, test separate Cline task IDs or a client-owned record linking completed requests to visible replies, source revisions and approved decisions. Until then, verify current files on return and restate any decision that depends on an earlier answer.

## Run locally

```sh
python3 -B -m unittest discover -s quality/cline55
python3 -B -m quality.cline55.check
```

The first command uses synthetic envelopes. The second requires macOS, sandbox-exec, Node and npm Cline CLI 2.14.0. It creates a private temporary project and CLI profile. The same sandbox policy as [Round 54](../client54/README.md) restricts network access to the scripted loopback peer. All responses are handwritten. The check compares temporary views offline and removes disposable files on exit. It measures client behaviour only. It uses no model, Jetson, personal project or external service.
