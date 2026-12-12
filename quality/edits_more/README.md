# Native effort on longer edits · 12 December 2026

[Low saved time on three one-line edits](../effort/README.md) but missed one patch format. These six new tasks require 13 replacement lines. Each language has one two-file edit and one with interacting constraints. The [cases](cases.py) cover lease expiry, wrapping weekdays, fallback labels, offer ranking, finite quotas and tied maxima.

**Hypothesis.** Native Low can reduce total wait by at least 20% while retaining every High match on multi-line edits. Compare explicit High and Low on boost 32K with seed 1, greedy, presence penalty 1.5, cache disabled, 1,536 reasoning tokens and 3,072 total. Keep other settings fixed. Alternate order each task and reverse the pairs on a second pass.

**Scoring.** Use the [static grader](../edits/README.md#how-to-score). Its 24 hand-traced examples apply only to reviewed replacements and unchanged submissions. Record unresolved edits separately. Require all six pairs per pass, retention of every High match, no additional format failures, cutoffs, signal mismatches or loops, and the time reduction in each pass. Count all wall time. Also report time to first final text, total tokens, pooled generation rate, peak temperature and minimum RAM. Unresolved cases preclude promotion. Keep defaults and the original 18 held-out tasks untouched regardless of this development result.

## Results

Low reduced total wait by 26.96% and 26.62% in two orders of the same six edits. It generated fewer tokens overall, though the median request took longer. Both modes matched five reviewed edits and passed 19 of the 24 examples per pass. On `py_offer`, each matched one of the two lines. The grader could not score the remaining five examples. All 24 replies had the required format and reasoning signal, without loops or cutoffs. No model code was run or answers retained. Keep Low optional because the sixth edit is unresolved.

| Pass | Effort | Total seconds | Median seconds | Tokens | Generation tokens/s |
| --- | --- | ---: | ---: | ---: | ---: |
| First | High | 113.484 | 12.44 | 3,015 | 28.65 |
| First | Low | 82.891 | 14.95 | 2,116 | 28.18 |
| Reverse | High | 111.933 | 12.35 | 3,015 | 28.93 |
| Reverse | Low | 82.140 | 14.80 | 2,116 | 28.44 |

The [first pass](../../results/2026-12-12/lab-10/first/) peaked at 49.03 °C with 2,057 MiB minimum available. The [reverse pass](../../results/2026-12-12/lab-10/reverse/) reached 49.78 °C with 2,054 MiB minimum. Both ran on standard MAXN. The [summary](../../results/2026-12-12/lab-10/summary.jsonl) includes time to first final text for each request in task order. Recreate it locally with the following command.

```sh
python3 -B -m quality.edits_more.report results/2026-12-12/lab-10/first results/2026-12-12/lab-10/reverse
```

## Reproduction

**Offline preparation.** From the repository root on the Mac, run the following. The [helper](prepare.py) checks the [manifest](frozen.sha256) before copying the unchanged request client, guard wrapper and grader into a fresh private directory with only these development edits.

```sh
python3 -B -m unittest discover -s quality -p test_edits_more.py
work=$(mktemp -d)
python3 -B quality/edits_more/prepare.py "$work/first"
python3 -B quality/edits_more/prepare.py "$work/reverse"
```

**Live run.** Follow the [Jetson preflight](../../AGENTS.md#run-jetson-experiments-safely) and [guarded procedure](../effort/README.md#reproduction). Copy each prepared directory to a fresh runtime directory. Use `bash "$out/edit_live" dev_effort` under nohup, then add `--reverse` for the second directory after verifying the first pass. Each JSONL starts with a control probe and contains 12 scored requests. Verify the six task IDs against these cases, since the historical client uses the same phase name. Stop on failed preflight, guard failure, unexpected order or incomplete streams. End the client to roll back. No serving changes are needed.
