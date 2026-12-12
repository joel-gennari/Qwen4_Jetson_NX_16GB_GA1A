# Stop the retry after one line

The first rewrite comparison fixed four logic errors and one format failure but a retry continued into commentary and hit the limit. Reject that policy. Test one change to the rewrite call only. Ask the server to stop on a newline. Keep 128 tokens, greedy decoding, edits route, Off, all other settings, public decision rule, cost limit, no added cutoffs, review and rollback from [the rewrite plan](REWRITE.md). A fence or an incomplete line still fails, even on a normal stop. No local trimming of old answers.

Reuse the 40 first attempts. Reissue **all** 17 eligible rewrites identified by the two public checks. Score with every original cost and actual new retry time. No outcome-based exclusions. If the same gate passes, use the independently frozen 24-task replication with alternating pairs. Only the rewrite requests receive the stop. Require at least two behavior fixes there too. No other prompt or setting selection on replication. This is a budget for short single-expression tasks only.

Use [live](live) with the Python entry point changed from quality.repair18.run to quality.repair18.line. Manifest the rendered launcher and runner. Archive verdicts without private text. With no profile change, stopping the client restores ordinary use.
