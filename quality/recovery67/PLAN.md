# Round 67 · Recover a supervised edit

Hypothesis. Persisting the intention and both file identities before an atomic exchange lets the next process distinguish a completed write from a pending write. Independent checks can catch a regression even when a local check passes.

Use a disposable checkout and a separate owner-only journal. Compare uninterrupted completion with an abrupt process exit after the exchange and before acknowledgement. Count writes using the candidate inode and backup identity. Require successful reconciliation without a repeat exchange, no verified status before all checks pass, an explicit rollback on regression, invalidation after external edits and no loss of an intervening edit. Test path collisions, unsafe links, stale approval, malformed state and interrupted rollback separately. Require the original permissions, previous verified record and unrelated files to survive.

Use only synthetic files and checks. Never execute generated answers. Discard the temporary directories to roll back. No service or chat changes.
