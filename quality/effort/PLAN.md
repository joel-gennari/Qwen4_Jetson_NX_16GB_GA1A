# Development screen · 12 December 2026

Hypotheses and gates before inference

- The installed template maps enabled thinking to High and changes the prompt for Low. Compare rendered token IDs in memory with special tokens parsed. Require three distinct sequences across Off, enabled, High and Low, enabled equal to High, 32K and default penalty 1.5. Stop on a mismatch.
- A grammar over all 27 answers may prevent formatting failures without suppressing thinking. Compare free and constrained answers separately for Off and Full. Require more valid answers, no lost solutions and a separate reasoning signal for constrained Full. Stop the Full grammar trial on missing signal or malformed constrained content.
- Zero penalty or Low may save time without losing solutions. Compare Full with and without an explicit zero, then explicit High against Low with penalty unchanged. Require all baseline solutions retained and fewer generated tokens and less wall time or more solves without extra cutoffs. Confirm on real edits including repetition and identifier checks before changing defaults.

Use three new synthetic development tasks with independently scored gaps. Keys in [trial.py](trial.py) are never sent. Reject malformed replies and cutoffs, counting their constraints as unscored. Alternate pairs, seed 1, greedy, cache disabled, total 3,072 and enabled cap 1,536. Discard all reasoning and non-patch content. Record first nonblank final text and total wall time including rejected replies. These are screening comparisons only. Keep the held-out edits untouched. No serving changes. Rollback is to end the client and omit request overrides.
