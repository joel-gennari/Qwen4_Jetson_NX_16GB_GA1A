# Round 90 · Reusing incomplete replies

**Keep regenerating on a changed request.** Native continuation retained 486 of 986 streamed characters across eight changes (49.3%). It worked on four tasks. On another, an independent check caught an incorrect answer that would otherwise have been presented as final. Ordinary chat lacks such checks for arbitrary topics.

## What was measured

[Round 89](../typing89/README.md) tested edits to a finished drawing. Here the [synthetic client](trial.py) closed a stream at a predetermined visible character count before a stop event, waited for the slot to clear and submitted a revised task. All 32 interrupted streams across the two comparisons met this condition. No draft was committed to history, saved or executed. The static checks compare selected markup attributes and structure, Python syntax trees, SQL patterns, parsed JSON or INI, CSV rows and exact lines of text. The checks are task-specific and cannot prove visual or general program correctness.

The hypothesis was that keeping complete lines from the interrupted draft could beat a new answer, including the cost of rejecting any bad continuations. Each comparison had its own direct control. The order was AB, BA, AB, BA, AB, BA, AB, BA with one pair per task. A always regenerated from the complete revised request. B used one of two strategies.

- [Model decision](../../results/2026-12-16/lab-90/decision.jsonl) asked Qwen to choose KEEP and supply the suffix, or NEW and supply the entire answer. It chose NEW seven times and returned one invalid decision. Three first attempts passed. After five retries the path passed 6/8, equal to the direct control, and took **38.460 s vs 18.294 s**. No answer text was retained.
- [Native continuation](../../results/2026-12-16/lab-90/native.jsonl) replayed the same tasks after this result. It discarded the trailing partial line and stopped at the first complete line containing a removed word. At least 24 non-padding characters had to remain. It sent the prefix as assistant content after the revised user request with native continuation enabled. The model received no checks or answers. A rejected result incurred one complete regeneration. Three insufficient prefixes went directly to regeneration.

Both used one warm boost72 32K slot with r88, raw loopback chat completions, temperature 0, seed 1, presence penalty 1.5, thinking off and a 320-token generation allowance per call. Each initial draft disabled prompt reuse. Revised calls enabled it. The timer starts at cancellation and ends after checking the entire revised answer, including any fallback. Initial writing time, the terminal scheduler, human typing and SSH are excluded. A forced prefix can change the answer. The timing is across eight different edits, with one observation per arm per edit. All cases are now used.

## Native continuation results

| Task | Direct ms | Candidate ms | Kept / received characters | Outcome |
| --- | ---: | ---: | ---: | --- |
| HTML list | 1,963 | 1,265 | 140 / 165 | Passed |
| JSON records | 2,520 | 2,519 | 0 / 101 | Ineligible, both failed |
| Python definitions | 2,177 | 2,177 | 0 / 125 | Ineligible, both failed |
| CSV rows | 2,046 | 1,441 | 111 / 112 | Passed |
| SVG circles | 3,331 | 2,627 | 133 / 140 | Passed |
| INI configuration | 1,682 | 2,892 | 0 / 90 | Rejected, recovered |
| SQL inserts | 2,463 | 2,028 | 102 / 140 | Passed |
| Repeated prose | 1,840 | 1,839 | 0 / 113 | Ineligible, both passed |

The repeated bank finished in **16.788 s vs 18.020 s** (6.8% less time). Both paths passed 6/8 after fallback. On the four successful continuations, old characters made up 486/966 of the revised answers. These are character counts, independent of how many prompt tokens the inference cache reused.

The INI change moved an override from the last key to the first. Looking for removed words let 86 characters through. The first answer failed the checker, adding about 1.2 s before recovery. A [hand-written regression](test_trial.py) demonstrates how an unchanged key can acquire a different value. No original response was retained to diagnose the precise model error. Test target verification of speculative tokens before considering automatic reuse.

## Verification

Run from the checkout root without a model.

```sh
python3 -B -m unittest discover -s jetson/partial90
python3 -B -m jetson.partial90.report
```

For device work follow the [live experiment procedure](../../AGENTS.md#run-jetson-experiments-safely). The decision run used the initial client. The later client adds `--native` and records the proposed prefix length. Each ran in its own private directory under the exclusive runtime lock and the one-second client guard, only on an idle serving slot. The decision run peaked at 47.31 °C with at least 1,775 MiB available. The native run peaked at 47.63 °C with at least 1,903 MiB available. Both exited successfully. The same model process stayed awake, the profile matched the pre-test copy and the authenticated gateway smoke checks passed. No deployment or settings changed.
