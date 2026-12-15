# Round 65 · What survives a long conversation?

[Design](PLAN.md) · [Long requests](../../results/2026-12-15/lab-65/summary.json) · [Short requests by type](../../results/2026-12-15/lab-65/by-type.json) · [Wording diagnostic](DIAGNOSTIC.md)

## Why a direct reply reached 20/20

The [Round 64 short bank](../distill64/bank.py) required a single exact value, sequence or tightly constrained edit. An answer with Markdown or a derivation could be mathematically correct and fail delivery. The same one-call solver received the full conversation and the following [system message](../../chat/specialists.py). Internal thinking stayed enabled.

> Follow the requested output format exactly. Omit headings, Markdown, quotes, reasoning and explanations unless explicitly requested. Return only the requested result.

| Task | Direct | Guided direct | Guided distilled | Guided combined |
| --- | ---: | ---: | ---: | ---: |
| Maths | 0/4 | 4/4 | 4/4 | 4/4 |
| Reasoning | 0/2 | 2/2 | 2/2 | 2/2 |
| Selection | 1/4 | 4/4 | 4/4 | 4/4 |
| Extraction | 3/4 | 4/4 | 3/4 | 4/4 |
| Constrained text | 2/2 | 2/2 | 1/2 | 1/2 |
| Code-related values | 4/4 | 4/4 | 4/4 | 4/4 |
| **Total** | **10/20** | **20/20** | **18/20** | **19/20** |

[Manual review](../../results/2026-12-15/lab-64/review.json) found that six direct failures simply bolded the correct result. Three added prose on the ferry, ribbon and locker questions. Only the ticket decision missed the required value by choosing an unpaid entry. The guided replay corrected that answer too. The reminder contains no payment logic. These are paired observations on reused tasks, so the change in content cannot establish a reliable reasoning benefit. The code-related tasks cover a slug, configuration, a version and an array slice. General writing and software repair need different checks.

## Long requests

The two [dictations](narrative.py) contain false starts and corrections. One requires a scanner selection under a revised width and total cost limit with a speed tie. The other requires the runtime of four overlapping interviews plus opening and credits. The [two archive tasks](history.py) place active instructions early, a correction midway and a request at the end. The smaller histories use 78 closed records. The longer versions interleave additional records for 390 in total. These are four unique tasks with two repeated measurements. The archives are repetitive and explicitly marked irrelevant. There are no real transcripts or external tools.

| Task | User words | Handoff words | Direct input tokens | Distilled solver input tokens | Exact outcomes |
| --- | ---: | ---: | ---: | ---: | --- |
| Scanner | 1,038 | 167 | 1,481 | 437 | All three passed |
| Radio | 991 | 223 | 1,187 | 350 | All three passed |
| Dispatches, 78 records | 2,428 | 104 | 3,703 | 243 | All three passed |
| Python tuple, 78 records | 2,434 | 82 | 3,695 | 208 | All three passed |
| Dispatches, 390 records | 11,404 | 63 | 16,714 | 194 | All three passed |
| Python tuple, 390 records | 11,415 | 58 | 16,710 | 166 | All three passed |

The [workflow](workflow.py) keeps the solver budget fixed at 1,536 thinking tokens and 512 more for delivery. Each assisted solver uses the same visible handoff from a separate 1,024-thinking-token interpreter with 512 more for delivery. That gives the chains a larger total budget. Every request used greedy decoding, seed 1 and a cold prompt on IQ1_M boost at 32K. Reasoning was detected and discarded. Only the final, visible answer was graded against a local key after trimming outer whitespace. No answer was executed.

Direct uses the full conversation. Distilled uses a fresh message containing only the interpretation. Combined puts the advisory interpretation alongside the original conversation, which takes precedence. The model reads both at once. Every solver gets any fixed material attached verbatim. Word counts exclude this attachment. Rendered solver token counts include it and the system message. The interpreter reads the full source again for each independent chain. Smaller solver inputs alone do not save total tokens or show better reasoning.

Every first answer passed. That misses the criterion for adopting a second pass. The long dispatch handoff preserved the filter, correction, route order, delimiter and leading zeros. The long Python handoff dropped the instruction to include zero-valued fields. The forced return expression preserved them anyway. Both dictations retained rejected values as background. The interpreter compressed the requests substantially but a shorter request can still lose meaning.

The medium run reached 1,462 MiB available. After the [isolated qualification](../../results/2026-12-15/lab-65/qualify.json), all long requests used the isolated one-checkpoint worker. The runtime profile and serving state were restored. Do not attribute timing differences across lengths to a single cause. The timings in the summary include the interpreter for each assisted workflow. No output was truncated or blocked.

## Wording diagnostic

[Eight follow-up calls](../../results/2026-12-15/lab-65/diagnostic.json) on three selected short cases reproduced all three control answer hashes. Each used the Round 64 guided solver at its original 512 thinking limit. This manual intervention measured sensitivity to a specific wording choice.

- **Survey.** Only later occurrences should be dropped. The interpretation excluded every occurrence of any repeated code and duplicated the table. Replacing only the repeated-code clause restored the correct answer. Removing just the second table also recovered the answer despite the flawed wording. Both changes together passed.
- **Radio credits.** The interpretation specified surnames, but the answer included given names. Explicitly excluding given names recovered the exact credit line.
- **Tile border.** Clarifying that the border fits inside the dimensions preserved the guided solve. The unguided answer had used the wrong count. The guided result cannot establish which interpretation the model used.

These results motivate checking task fidelity separately from solver compliance. A correct final answer can conceal an altered rule. An evaluator of meaning can also approve an instruction that a solver fails to follow.

## Three-pass comparison

See the [evaluator design](EVALUATOR.md) and [extended comparison](EXTENSION.md). The third request solves the task after an independent second request compares it with the original. The evaluator sees no solver answer or grading information. The solver receives no critique or source transcript. The system uses the visible draft unchanged only for a KEEP decision. REPLACE supplies new wording and ASK or an invalid response blocks the checked solve.

[Pilot and reused cases](../../results/2026-12-15/lab-65/evaluator.json) · [Fresh and controlled scores](../../results/2026-12-15/lab-65/analysis.json) · [Paired decisions](../../results/2026-12-15/lab-65/comparison.json) · [Review](../../results/2026-12-15/lab-65/review.json)

### What went into the scores

The [first six](fresh.py) were followed by [18 mixed tasks](challenges.py) and [12 separately authored confirmation cases](confirmation.py). Each includes corrections or distractors. Coding includes patch choices, constrained Python and SQL expressions and tracing a result. None requires a project edit or executing the answer. The [standard evaluator](evaluator.py) saw the original plus the interpreter’s proposal. The [second prompt](screen.py) asked the same model to establish the source requirements first and consider counterexamples. Its [recheck](RECHECK.md) was exploratory. It used the identical saved draft and verified the original request hashes. There is no hidden model state between passes.

The pilot ran both solvers separately. The five KEEP decisions reproduced identical solver request and answer hashes. Subsequent comparisons reused one cold first answer when the entire solver request was identical. A change in wording required a new solve. An ASK or invalid output scored as a blocked workflow, with no attempt to select a better answer from another branch. All exact scores below count one vote per distinct question. The last 12 are included in the 36.

| Cases | Guided direct | Distilled | Standard review | Source-first review |
| --- | ---: | ---: | ---: | ---: |
| Coding | 15/17 | 14/17 | 15/17 | 14/17 |
| Other | 18/19 | 18/19 | 17/19 | 18/19 |
| All fresh | **33/36** | **32/36** | **32/36** | **32/36** |
| Confirmation subset | 11/12 | 11/12 | 11/12 | 11/12 |

### When review changed the outcome

The standard evaluator kept 31 drafts, replaced four and asked for clarification once. It gained one answer and lost one relative to two passes. All three initial workflows scored 11/12 on confirmation, with different misses.

- **Thumbnail strip.** The interpreter supplied a completed line of Python instead of the instruction. The two-pass solver returned the whole function. Review restored the output constraint and recovered an exact answer. The guided direct solver already passed.
- **Workshop certificates.** The user specified two stamps. A later reference to being entitled to one concerned the certificate. The evaluator asked whether a single stamp should qualify, blocking an otherwise correct answer.
- **SKU comparison.** Review restored the omitted non-null ASCII constraint. Both answers passed. The other rewrites restated the credit-list rules or duplicated dock code that was already attached.
- **Remaining failures.** The quota solver reversed the missing-value conditional despite an accurate draft. The trace solver included code alongside the correct result after the interpreter added a loop-completion instruction. The coach answer was correct but bolded. The last two are delivery failures even though the narrow automatic grader recognises only the Markdown wrapper.
- **Direct trade-offs.** Distillation recovered the model-railway total and the dial return line. Direct had returned the whole function for the dial. Direct alone avoided the trace and coach delivery errors among the initial workflows.

The earlier four selected tasks reproduced all four draft hashes. The standard reviewer approved all four, including the changed repeat rule and the ambiguous tile boundary. It also accepted the long Brook draft in the shorter replay without restoring the zero requirement. None of these selected examples contributes to the 36.

The second reviewer kept 34 of the 36 drafts. It removed duplicate material from the time-window question and an abandoned rule from the bookmark question. Neither edit changed the exact score. It kept both the successful certificate draft and the answer-shaped thumbnail draft. It also kept all four reused drafts. Both reviewers therefore missed the repeat-rule error in the survey.

The cases are small synthetic examples, with a high initial solve rate. Counting the same answer twice after KEEP offers no independent replication. The heading example mentions two instances of a word although the full line has three, two after the slash. The traversal key assumes recursive depth-first order. Preserve these limitations when interpreting small differences.

### Can the evaluator recognise a known error?

Each [paired check](EXTENSION.md) used a correct, independently written instruction and a version with a single altered constraint. There were 12 source tasks, six coding and six other, drawn from the mixed set. Reviewers saw each variant in a separate request. Only the evaluator was tested here. The grading host kept the labels. Manual review checked whether each replacement actually corrected the targeted defect.

| Reviewer | Flagged changed drafts | Repaired target | Rewrote a faithful draft |
| --- | ---: | ---: | ---: |
| Standard | 12/12 | 11/12 | 5/12 |
| Source-first | 11/12 | 11/12 | 3/12 |

Both repaired all six planted coding defects. The failure was the filing order. When the erroneous draft said oldest first, the standard reviewer repeated that error and the second accepted it. Both rewrote the faithful draft and lost the explicit newest-first ordering. A correct target repair can still contain extraneous copying. These numbers measure a specific defect, not full task success. The 50% error rate was intentional and says nothing about how common errors are in ordinary use.

### Focused comparisons

The [focused comparison](CONTRAST.md) explicitly supplied two readings on five selected cases. With and without the draft, the model picked the correct interpretation in both answer orders for the survey, tile border, loop output and SKU. The [filing-order case](../../results/2026-12-15/lab-65/contrast.json) failed both ways, including one response with additional text. Each condition scored 8/10 across five paired questions. No draft effect was observable on these choices. This establishes that the same model can recognise some distinctions when prompted. It does not prove the cause of an open-ended miss. The same model can repeat a mistake across fresh contexts.

All 332 calls across 25 guarded runs stopped normally. Peak temperature was 49.187 °C and minimum available RAM was 1,462 MiB. Only the visible synthetic answers were reviewed privately. No operational prompts, outputs or reasoning are in the published measurements.

**Decision.** Keep the authoritative request. Use output guidance for strict answers. There is no net gain from automatic evaluation on fresh drafts. If investigating another intervention, test a targeted check for answer-shaped handoffs or copied attachments. Verify actual code behaviour independently. A faithful prompt cannot establish that an implementation is correct.

## Reproduce locally

From the repository root run the following checks against the sanitised records.

```sh
d=results/2026-12-15/lab-65
shasum -a 256 -c "$d"/*.sha256
python3 -B -m unittest discover -s quality/long65
python3 -B -m quality.long65.trial | diff - "$d/summary.json"
python3 -B -m quality.long65.breakdown | diff - "$d/by-type.json"
python3 -B -m quality.long65.evaluate | diff - "$d/evaluator.json"
python3 -B -m quality.long65.analysis | diff - "$d/analysis.json"
python3 -B -m quality.long65.comparison | diff - "$d/comparison.json"
```

For a development replay only, follow the [device procedure](../../AGENTS.md#run-jetson-experiments-safely). Use a fresh private destination per run. Stage smoke, dictation and medium separately with `python3 -B -m quality.long65.trial build NEW_DIRECTORY GROUP`. The [isolated procedure](ISOLATION.md) uses `python3 -B -m quality.long65.isolated NEW_DIRECTORY GROUP` for smoke and long. Copy each bundle into a new private directory under the runtime. From the runtime root start `nohup bash DIRECTORY/run >DIRECTORY/dispatch 2>&1 </dev/null &`, inserting `--smoke` after the script name for the isolated qualification only. Check lock, profile, hashes, port, telemetry, exit and restoration between runs. Validate all private responses and request hashes with [trial.collect](trial.py) locally. The isolated worker checks transport completion. The local grades decide whether to proceed.

The [diagnostic](diagnostic.py) takes the original private Round 64 confirmation folder as its final argument for both build and collect. It checks the historical evidence before reconstructing the guided solver inputs. Without that folder only the sanitised evidence and local consistency checks are available. Preserve historical records. Keep all raw text and logs outside Git and use fresh cases for independent comparisons.


For the evaluator experiments the [pilot](evaluate.py), [extension](extended.py) and [recheck](recheck.py) use the same `build NEW_DIRECTORY GROUP` and `collect DIRECTORY GROUP` interface, with the guarded regular client. Use a separate checkout for a replay so collect cannot overwrite existing evidence. The pilot groups are proof, known, brook and fresh. Brook requires the long bundle as a sibling. Run the extension groups mixed1–3, pairs1–2 and confirm1–2. Prefix known, fresh, mixed1–3 and confirm1–2 with v for the recheck and keep the original bundles beside them. Never reuse this bank for an independent quality claim.

The [focused comparison](contrast.py) uses the same build and collect interface without a group argument. Retain the known, mixed1 and mixed2 private bundles as siblings for input verification.
