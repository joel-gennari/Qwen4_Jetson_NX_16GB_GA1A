# Coding round 2 · 2026-12-12

Goal from the operator is 40–50 generated tokens/s for one coding chat, ideally higher. Compare 8K profiles with the same IQ1_M weights and greedy requests. The original IQ1_M mixed Q8 DFlash2 depth 3 is the control. Never time an active user request or retain private chats.

Prediction before this round's measurements: a sparse repetition-penalty lookup will improve the median with identical output on the four coding prompts at the same draft settings. A slightly deeper draft or confidence cutoff may get the median to 40. Failure to clear 40 still permits a useful improvement. Do not lower the target precision, skip verification or count prompt tokens towards the goal.

[Fixed prompts](jetson/coding.py) cover four complete Python functions with a 512-token cap, two short code-tracing checks and one prose control. Take the median of the four per-answer decode speeds (server timing). Report each cap or format failure. Compare end-to-end time as well. Parse Python and review the requested logic without executing model output. Syntax alone does not establish correctness. Record raw timings and answers, telemetry, library identity, launch settings and failures. Recheck the winning setting against the original control with two extra coding prompts. Report those separately as well. Avoid promoting a small speedup at the expense of correctness or broad chat usefulness. Keep an easy rollback.

## Exploratory code editing extension · 14:07 UTC+11

The four fixed tasks ask for new code. A separate opportunity is editing existing files, where many tokens come from the input. Prediction before running edits.py is that an ngram-simple lookup before DFlash2 can clear 40 generated tokens/s on both edits with an unchanged reference syntax tree. Compare two identical requests with and without lookup. Use the same Q8 three-token DFlash2 fallback, IQ1_M and shortlist. Report edit rates separately, including total time. Never count these as writing new code at that rate. The module references were written before generation. The AST check rejects different but equivalent implementations too, so inspect any mismatches. No generated code runs.
