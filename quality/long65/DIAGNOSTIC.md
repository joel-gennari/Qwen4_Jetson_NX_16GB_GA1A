# Inspect the handoff

The [short conversation review](../../results/2026-12-15/lab-64/review.json) identified three synthetic examples where the solver lost an answer. Test sensitivity to a single edit on each used case. This is a retrospective intervention on the visible text. No interpreter tuning or new independent scores.

Replay the [guided distilled input](../distill64/REMINDER.md) unchanged as the paired control. Keep thinking enabled at 512 with 512 more tokens for delivery, greedy seed 1, no cache and the same attachments. Require the same request and answer hashes as before for a stable control. Grade the first visible reply exactly as before. A repair recovers a failed answer from a stable control. A newly wrong response counts as a loss, even on a semantically better instruction.

- On seabirds, replace only the repeated-code clause with the original restriction on later repeats. Independently remove the extra verbatim copy of the table. Cross these two changes so each comparison can hold the other fixed.
- On mural, clarify that the one-tile border lies inside the rectangle. The guided control already passed. Check for a regression.
- On byline, strengthen the existing surnames instruction by explicitly excluding given names. Check whether the solver follows that equivalent constraint.

No other changes. Run only after the isolated job has finished and chat is restored and idle. Use a fresh guarded client on boost, with grades and keys kept local. Stop the client to roll back. No defaults change.
