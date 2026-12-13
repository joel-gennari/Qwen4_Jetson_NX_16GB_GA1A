# After the 3K pilot

The preliminary request asked the right question, waited for the user, preserved the full data field and got the correct code. The answer reused only 2,061 of 3,092 tokens. Under 90%, so the diagnostic stopped before an uncached repeat.

The [long-prompt checkpoint offsets](../../jetson/lab/checkpoint.py) include a checkpoint 132 tokens from the end. The check adds roughly 145 tokens beyond the shared input. The observed reuse is consistent with falling back to an earlier 1,024-token batch boundary (13 + 2 × 1,024). The same prefix can therefore be valuable on long requests even without reusing the last batch. Shortening the instruction might affect question quality.

Keep the qualified wording unchanged. Use the same live driver with 22,000 filler tokens on a fresh synthetic request after a different workload. Require >=90% reuse, unchanged supplied data, a relevant question and correct answers with and without cache reuse. Retain all reported counts, including misses. Report the planning wall time separately from the two answer reads. Same guard, limits, rollback and no timing generalization.
