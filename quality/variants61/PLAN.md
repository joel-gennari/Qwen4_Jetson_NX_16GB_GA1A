# Round 61 · Does the next precision help on the Orin NX?

**15 December 2026 · Before inference.** IQ2_XXS may improve first-pass patch selection over IQ1_M. A separate question is whether supplying a checked caller example helps the same model. The [mixed quality scores](../../QUALITY_AND_SSD.md) do not establish a coding gain.

Use the same Qwen4-35B-A3B release, mapped IQ4_NL table and tokenizer. First require an exact digit answer on each stock target with no draft. On each quant then use the [boost libraries](../../jetson/boost.sha256), template, Q8_0 DFlash2 depth four, physical batch 1,024, one 8,192-token slot, coding route, greedy seed 1, presence penalty 1.5, Short 512 in 3,072 total and cold prompts. Use an 8K window on both for headroom. Repeat the digit check. No snapshot endpoint. Keep the 32K chat profile unchanged.

- Compare twelve fresh two-file Python cases directly, then compare the same cases with one checked caller example. Interleave these conditions, reversing order on alternate tasks. Score each independently with no conversation or retries. Compare quantisation within each condition, and examples within each quantisation. Use a single block per model, IQ1_M first. Report timing descriptively only.
- Require the exact correct letter after trimming whitespace and a normal finish. Count wrong choices, format errors, and cutoffs separately. Record paired gains and losses. A candidate needs more direct solves without additional format failures, cutoffs or guard violations to merit confirmation. The example arm is secondary. Never execute outputs. Keep raw logs and prompts from the runtime out of Git.
- Use an idle guarded session with automatic restoration. Stop at 75 °C or below 1,200 MiB available. If a candidate cannot run safely, retain IQ1_M. No automatic promotion. Even a clean gain requires unseen open coding tasks, real client context and full requalification. Twelve cases cannot resolve a four-point difference.

## Separate format diagnostic after scoring

The first run produced 31 format failures. Check whether the replies contain extra formatting or prose. Replay direct IQ1_M on caption, ledger and paint (three format failures with different generated lengths) and manifest (a valid control). Keep settings, guard and restoration identical. Record only shape, stop, thinking signal and token counts. Require the same input and generated counts and matching format status to describe a reproduction. No relaxed grading, precision comparison, retries or default changes. This small replay cannot explain all failures.
