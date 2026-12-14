# Round 52 · Returning to a paused conversation

**Hypothesis.** Saving a paused 25,000-token slot on the Jetson SSD and restoring it after an unrelated question can beat cold reprocessing without changing the answer. [Approval and limits](../../ROADMAP.md#jetson-kv-snapshot-trial) cover ordinary temporary files on an isolated 32K boost process. Keep transcript replay if any check fails. No changes to the production server or clients.

## Results · 15 December 2026

**Qualified for a future isolated conversation-switching test.** The median interruption fell from **72.62 s to 5.44 s**. All three pairs favoured restore. This is a measured result on one synthetic conversation with repetitive padding. Normal chat still uses transcript replay.

[Standalone smoke](../../results/2026-12-15/lab-52/smoke.json) restored all 1,024 prompt tokens in a round trip of 0.436 s. For the [full run](../../results/2026-12-15/lab-52/full.json), we strengthened the checks for positive checkpoint counts and accepted draft tokens, tracked validation overhead and repeated the short trial first.

| Pair | Path | Save s | Restore s | Sum s | Return prefill s | First text s | Entire detour s |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Reference | Uninterrupted | — | — | — | 0.620 | 0.631 | — |
| 1 | Cold | — | — | — | 69.566 | 69.575 | 72.682 |
| 1 | Snapshot | 1.366 | 0.917 | 2.283 | 0.706 | 0.716 | 6.059 |
| 2 | Snapshot | 1.281 | 0.432 | 1.713 | 0.677 | 0.686 | 5.395 |
| 2 | Cold | — | — | — | 69.526 | 69.535 | 72.599 |
| 3 | Cold | — | — | — | 69.536 | 69.546 | 72.617 |
| 3 | Snapshot | 1.276 | 0.469 | 1.745 | 0.646 | 0.656 | 5.438 |
| Median | Cold | — | — | — | 69.536 | 69.546 | 72.617 |
| Median | Snapshot | 1.281 | 0.469 | 1.745 | 0.677 | 0.686 | 5.438 |

Each column has its own median. Save and restore are client wall times. Median server times were 1.280 s and 0.468 s with a median combined 1.742 s. Return prefill is server time. First text starts at the return request, after any restore. Starting before the side question instead, median time to first text was 72.174 s cold and 5.070 s with snapshots. The whole detour saved 66.623, 67.204 and 67.178 s, including median validation and other client overhead of 0.004 s cold and 0.008 s for snapshots.

Every cold return processed 25,044 fresh tokens and reused zero. Every warm and restored return processed 44 fresh and reused 25,000. All seven continuations returned the same three facts byte for byte. Each 1,144,426,504-byte file retained five checkpoints and the draft state. Restored and uninterrupted answers accepted 9/16 draft tokens, cold answers 8/20. The full run including shutdown peaked at 49.312 °C with at least 1,474 MiB available. The standalone smoke peaked at 46.437 °C with at least 1,909 MiB available. Both wrappers exited zero, removed their own temporary slots and restored healthy 32K boost chat. No slot controls were added to normal chat.

The next switching test should include ordinary source text, same-topic follow-ups, isolation between conversations and a fallback on a stale or rejected snapshot. Keep snapshots private. They contain conversation state. These results include normal OS page caching and immediate reuse. No crash recovery, durable write or cold disk performance was tested.

## Frozen trial

The [client](client.py) uses a synthetic locker ledger. Alder, Birch and Cedar have integer values 174, 826 and 593, placed at the start, middle and end. The assistant acknowledges with 7. The follow-up asks for those three integers in order as a JSON array. The unrelated question asks for the total apples in two cartons of two. Its answer is 4. All requests use slot 0 on loopback 18094, temperature 0, seed 1, thinking off and the coding route.

- Render each input with the active chat template. Count special tokens with the server tokenizer. Fit only the padding. Check that the follow-up retains the exact token prefix. Store hashes of the three token arrays. No model answer or project data goes into the report.
- Give the priming and side requests a one-token digit grammar and verify each digit. The deliberate one-token limit ends these calls before the sampled digit enters the slot. Check both prompt telemetry and the idle slot's actual token count. The real continuation has 48 tokens with no grammar. It must finish normally, return only the correct three integers and match the warm answer byte for byte. A failed check ends the run.
- Start with a 1,024-token smoke prefix. Run warm, cold and snapshot paths, using the same 800-token interruption as the full trial. Only after this gate passes, prepare the 25,000-token prefix and record its uninterrupted warm answer. Run three pairs in cold/snapshot, snapshot/cold and cold/snapshot order. Start every arm with a complete cold prefill.
- On the cold path displace the prefix with the unrelated request and resend the whole conversation uncached. On the snapshot path save to a fresh file before the interruption and restore it afterwards. Verify token counts before and after, matching file size and read/write counts, draft-state append and restore logs, matching checkpoint counts and active draft proposals. Reject state warnings, missing cache reuse and incorrect answers. Warm and restored continuations must reuse every prefix token. These are behavioral checks of recurrent and index state, not tensor-level comparisons.
- Remove only the current trial file. The [guarded launcher](../../jetson/snapshot52/README.md) owns server isolation and final cleanup, including interrupted runs.

## Measurements

The report separates server prompt and generation timings from client wall time. For each arm, `first_s` in the return row starts at the continuation request. `first_after_detour_s` and `detour_s` start after the priming call, before any save. They include the side question, intervening checks and any restore. They end at the first nonblank continuation text and final stream completion respectively. Save and restore wall times measure the HTTP calls. The server's own times are separate. No filesystem cache eviction or explicit fsync is requested. Reopening a just-written file can use RAM and cannot establish physical disk throughput or crash durability.

The [one-second guard](../../jetson/tune/monitor.py) covers the isolated server and client. Record peak temperature and minimum available memory per run, including the last sample before each run. Report overall telemetry through the end of the client. Check the complete guard file after shutdown too.

Only a full run with all checks passed, median save plus restore wall time **under five seconds** and a shorter median whole detour than cold replay sets `eligible` true. A successful smoke test alone is never sufficient. Confirm a zero wrapper exit, restored baseline and healthy access separately before any follow-up.

## Offline verification and launch

Run `python3 -B -m unittest discover -s quality/snapshot52` and `python3 -B -m unittest discover -s jetson/snapshot52` from the source root. Fixtures simulate slot operations, errors, timing, stale data, telemetry and cleanup without a network connection. Follow the [launcher steps](../../jetson/snapshot52/README.md#launch) only on an approved idle device. The staged worker invokes the client with the private bundle directory and optional `--smoke`. Never publish raw logs or slot files.
