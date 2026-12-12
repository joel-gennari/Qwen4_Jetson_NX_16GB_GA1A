# Can one failed test improve a repair?

The [12 existing repair tasks](../repairs/README.md) each offer three hand-written choices at three positions. We supplied one [new example](examples.py) per task. We tested all 27 combinations locally before asking the model and discarded any example that identified the only solution. Every example left 2–13 plausible patches. The model never received the 62 original test cases or their scores.

[Build](build.py) verifies the existing table and derives [the allowed choices](allowed.json) from the public example alone. Only reviewed, prewritten alternatives run in this step. No model text is executed. A grammar can restrict a choice to the patches that passed the example because there are only 27 candidates. Ordinary free-form programming lacks such a table.

## Paired retry screen

1. Ask for three letters with a grammar permitting all 27 combinations. Grade the first answer independently.
2. Only when the public check fails, allow one correction. Supply the previous choice, failing check and expected result. Constrain the revision to combinations that passed that example. Otherwise stop.
3. Score the final candidate against the original key after generation. Require at least two additional solves, no lost solves and more solves per hour including retries. The two approaches share the same initial attempt. This is a development comparison. It combines feedback and filtering.

## Results on the live 32K boost profile

| Method | Solved | Failed checks / 62 | Requests | Total seconds | Median per task |
| --- | ---: | ---: | ---: | ---: | ---: |
| [First answer](../../results/2026-12-12/lab-17/feedback/summary.json) | 0/12 | 39 | 12 | 19.51 | 1.64 |
| One retry on public failure | 4/12 | 21 | 23 | 38.77 | 3.39 |
| [Public check and filter up front](../../results/2026-12-12/lab-17/direct/summary.json) | 6/12 | 18 | 12 | 20.88 | 1.72 |

The retry passed the development screen. We then tested the same public example and filter from the start. The single pass retained all four retry solves and added run-length encoding and a sliding window. This follow-up ran separately. The prompt and routing changed, so avoid attributing the improvement solely to the timing of feedback. The total includes all request wall time but excludes offline preparation. All responses finished normally with the required format.

A uniform random draw from each filtered set would average 2.93 extra solves across the 11 retries or 3.04 solves across all 12 direct choices. Each task has one winner. The first-pass score was unusually low. The previous [Full result](../repairs/README.md) used a different build and protocol.

## Sensitivity to labels

With the public test up front, [cycling each menu](rotate.py) so B becomes A, then C becomes A, reduced [solves](../../results/2026-12-12/lab-17/rotate/summary.json) from six to one and four. We mapped each response back to the original code before scoring. No task passed in every order. Reject the apparent six-solve result as evidence of consistent repair ability.

For the next development screen, test [exact replacement text](fragments.py) instead of labels on all three orders. Keep the same examples, full set of test-passing options, sampling and tasks. A larger 128-token allowance accommodates code fragments. Rotate the starting order between tasks. Require at least six solves in each order, four tasks solved across all three and no malformed replies or cutoffs to advance to fresh tasks. Stop the client on an operational error. No serving changes.

[Exact replacements](../../results/2026-12-12/lab-17/fragments/summary.json) scored **4, 8 and 6 of 12**. Four tasks passed in every order (webhook retries, run-length encoding, sliding window and LRU). The original order missed the six-solve threshold, so keep this experimental. All 36 replies matched an allowed patch with no cutoff. On inspection, the model selected the same incorrect partial-update patch in every order. Agreement cannot replace a behavioral test. These are repeated presentations of twelve tasks, not 36 independent problems.

For the next trial use fresh, reviewed bugs and separate visible and hidden checks. Compare test filtering alone with model choice among the passing options and report the uniform selection baseline. Preserve order checks. Do not make the helper automatically run model output.

## Reproduce offline

Run from the Mac source root with Python 3.10+, Node and a C++17 compiler. Review the [prewritten programs](../repairs/tasks.py) and [generator](../repairs/freeze.py) first. This step compiles only those programs. Scoring uses table lookups.

```sh
shasum -a 256 -c quality/repairs/frozen.sha256
python3 -B quality/feedback17/build.py | diff - quality/feedback17/allowed.json
python3 -B -m unittest discover -s quality/feedback17
base=results/2026-12-12/lab-17
for run in feedback direct; do
  python3 -B -m quality.feedback17.report "$base/$run" | diff - "$base/$run/summary.json"
done
for run in rotate fragments; do
  python3 -B -m quality.feedback17.stability "$base/$run" | diff - "$base/$run/summary.json"
done
```

For live synthetic checks, follow [preflight and restoration](../../AGENTS.md#run-jetson-experiments-safely) and the [fresh directory procedure](../arrays17/README.md#reproduce). Use [frozen.sha256](frozen.sha256) for the retry, or the corresponding direct, rotate or fragments manifest for that phase. Copy the selected manifest as frozen.sha256 into the new directory and preserve the listed paths. Use the [feedback wrapper](live) at its top level. For other phases substitute the selected module name for `quality.feedback17.run` in the top-level wrapper only. Launch with no additional arguments. Verify the 32K boost libraries, guard, routes, exit code and server after each phase. Keep the independent grading key on the Mac.

Every run uses seed 1, greedy, Off, penalty 1.5 and fresh prompts. The letter requests have a 16-token cap. Each repair has a 90-second deadline including a possible retry. A constrained answer is mapped to an ID and checked against the table, never evaluated as source.
