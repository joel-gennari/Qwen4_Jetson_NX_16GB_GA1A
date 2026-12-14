# Specialist selection · 14 December 2026

**Hypothesis.** Matching the requested action and the intended UI element, while distinguishing quoted examples, excluded changes and unrelated code, will route more requests correctly.

Freeze two disjoint synthetic English banks before scoring either. Choose exactly one expected route for each task. Use general help for unrelated requests, conflicting workflows and unclear requests. Explicit prefixes override intent. Each line starts with the expected class. C means design critique, F frontend, W interface wording, G general, X mixed or unclear (general), M manual with an extra letter for the expected class. Escaped newlines represent literal line breaks.

Use the public matcher at commit 15f985f as baseline. Select one revision on development, freeze it, then evaluate old and new together on confirmation once. Count exact class including manual source, preserved correct answers, gains, losses, wrong specialists, misses and unnecessary activations. Require more total confirmation matches, no per-class reduction in correct routes, no increase in unnecessary activations on G or X, all commands correct and the existing specialist tests passing. Otherwise restore the previous matcher. Drop no examples. These banks measure routing only. No inference or private data. Retire both after this run.
