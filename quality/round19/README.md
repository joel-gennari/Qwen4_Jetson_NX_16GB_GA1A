# Does a fresh function fix a failed patch?

## Reasoning in code

On 16 unseen functions the previous one-line strategy solved 5. Allowing one final full function after two visible failures solved **11**. The six extra fixes handled trapped water, quoted CSV fields, division with a rotating remainder, last-match rules, subtractive numerals and the perimeter of a grid. All 11 passed [33 further checks](../../results/2026-12-12/lab-19/logic_check/stress.json). Two other answers passed the examples but missed hidden cases. Do not accept a patch solely because it passes two examples.

| Bank | First answer | With one-line retry | With final function | Total seconds in the same order | Cutoffs |
| --- | ---: | ---: | ---: | --- | --- |
| [Development](../../results/2026-12-12/lab-19/logic/summary.json) | 5/16 | 8/16 | 11/16 | 44.34 / 79.41 / 116.55 | 0 / 1 / 1 |
| [Independent](../../results/2026-12-12/lab-19/logic_check/summary.json) | 4/16 | 5/16 | 11/16 | 41.73 / 73.68 / 118.96 | 0 / 1 / 1 |

The prior method and the new method shared all their earlier calls. Only eight development and ten independent functions needed the final attempt. Correct fixes per measured hour dropped from 363 to 340 in development and rose from 244 to 333 in replication. Speed was inconsistent. On the independent set the first pass alone had the highest rate, 345, with the fewest complete solutions.

### Try one full function

Use the [Round 18 JSON job](../repair18/README.md#try-the-two-prompts). When the two short attempts fail the public checks, start a new request with the specification and two examples. Leave out earlier implementations and the rest of the chat. The helper prints a prompt or streaming API body without calling a server or running any code.

```sh
python3 -B -m quality.round19.assist < "$HOME/job.json"
python3 -B -m quality.round19.assist --api < "$HOME/job.json"
```

The full-function prompt permits variables and branches. It requests 384 tokens, thinking Off, greedy seed 1, no cache, and no newline stop. The benchmark client applies a 90-second deadline. Stop after this attempt. Review the diff and test in isolation. Avoid giving an editor unattended approval for edits or commands.

## Multi-file repairs

Each synthetic ticket requires changing two Python modules. A third module calls both in a pipeline. Each defective function breaks the pipeline even when its partner is correct. Each module has two visible examples and independent cases, as does the caller. The first request contains the ticket, contracts, both broken files and the caller. It gets 512 tokens.

1. Check both functions and the caller. Count the project once, requiring every public and hidden case to pass with exact types, correct values and unchanged inputs.
2. On a public failure, compare an identical joint request against asking for each visibly failed function separately. Preserve passing functions. If only the caller fails, retry both. The focused requests use the same helper as above with each function's specification and examples.
3. Reassemble the candidate and test the caller again. Stop if it fails. The helper does not select files or apply edits automatically.

The original request asks for one code block. The [secondary comparison](TRANSFER.md) also accepts two blocks to separate Python correctness from packaging. The same parsing rule applies to the initial request and repeated patch. Costs use the original schedule. After manual review, the dedicated [local worker](../README.md) tested each synthetic module in isolation, then tested a nested version of both definitions with the caller. Credited strict patches were also written into temporary files, compiled without importing the generated modules, read back and rechecked through the worker. This tests function contracts and integration. It does not test Python import resolution, dependency installation, file discovery or a real editor session.

### Prepare a two-module request

Save this example outside the repository as `$HOME/patch.json`. The first prompt includes two files with one function each and a read-only caller. Examples stay local until you request a focused retry for that function.

```json
{
  "name": "dispatch",
  "issue": "Partial cartons and the base fee are missing from the invoice.",
  "modules": [
    {
      "name": "cartons", "parameters": ["count", "size"],
      "spec": "Round the nonnegative item count up to whole cartons. Size is positive.",
      "broken": "count // size",
      "examples": [[[7, 3], 3], [[0, 4], 0]]
    },
    {
      "name": "invoice", "parameters": ["boxes", "price"],
      "spec": "Charge price per box plus 5 for a nonempty shipment only.",
      "broken": "boxes * price",
      "examples": [[[3, 2], 11], [[0, 2], 0]]
    }
  ],
  "caller": {
    "parameters": ["count", "size", "price"],
    "expression": "invoice(cartons(count, size), price)"
  }
}
```

```sh
python3 -B -m quality.round19.patch < "$HOME/patch.json"
# If only invoice fails, request one independent replacement.
python3 -B -m quality.round19.patch --failed invoice --api < "$HOME/patch.json"
```

Use `--failed cartons invoice` for both, or `--failed @caller` for an integration-only failure. With `--api` each output line is a separate chat completions request. Make a fresh request for each. These helpers print text, never send a request, execute code or change a checkout. Verify with separate regression cases before using a result.

### What the first two project sets showed

| Set | Joint patch | Same request again | Targeted retries | Seconds including grading | Accept one or two blocks, same order |
| --- | ---: | ---: | ---: | --- | --- |
| [Development](../../results/2026-12-12/lab-19/projects/summary.json) | 6/12 | 6/12 | 8/12 | 59.35 / 83.53 / 92.96 | [9 / 9 / 10](../../results/2026-12-12/lab-19/projects/layout.json) |
| [Independent](../../results/2026-12-12/lab-19/projects_check/summary.json) | 5/12 | 5/12 | 8/12 | 59.16 / 91.71 / 98.73 | [6 / 6 / 8](../../results/2026-12-12/lab-19/projects_check/layout.json) |

The development screen overstates the practical gain. Allowing two blocks recovers a working upload fix. The remaining stock import gain failed two additional tests with form feed and vertical tab. All eight strict solves passed three further caller cases each before those two post-hoc probes. [File checks](../../results/2026-12-12/lab-19/projects/files.json)

On the independent set, the retry fixed the side receiving the odd pixel when padding a glyph. A second gain replaced Python's valid `isascii` method, which the restricted worker rejects. A third repackaged a rail fare fix. All eight passed [24 additional caller cases](../../results/2026-12-12/lab-19/projects_check/files.json). The original joint patch gave about 304 complete projects per measured hour, identical replay 196, targeted retry 292. These extrapolations describe tiny synthetic projects only.

### Additional transfer checks

The [harder set](../../results/2026-12-12/lab-19/projects_hard/summary.json) stayed at **8/12** across all policies, even with both layouts allowed. All three retries repeated the original failure. One counted the greatest expiry per seat instead of the most recent expiry. Another ignored the size of each set when packing binders.

Three [synthetic reductions of this repository](history.py) cover declaration selection, context budgeting and scoped notes. We introduced two bugs per flow. These are not historical incidents. Two wrong answers passed both visible checks, so neither triggered a retry. Each strategy solved [0/3 under strict formatting](../../results/2026-12-12/lab-19/projects_history/summary.json) and [1/3 with both layouts](../../results/2026-12-12/lab-19/projects_history/layout.json). This limits the case for automatic use.

[Local retrieval](../../results/2026-12-12/lab-19/search.json) on three registered checkouts covered nine questions at each of two budgets. Repeating a search took a median of 41 ms at 10 KB and 47 ms at 46 KB. These are aggregate search times only. No private source was used for inference. Production fixes per hour and time spent reviewing a diff remain unmeasured.

## Timing and interpretation

Every trial used the running 32K boost, one slot, fresh inputs, greedy seed 1, presence penalty 1.5 and thinking Off. The client checked the edits route, reasoning signal and cache on each call under the one-second monitor. The 90-second deadline covered each model request. No weights or chat behavior changed.

Policy costs sum the selected request times and associated restricted grading times. The first calls are shared. The one-line pairs were collected in alternating order, then the retry decision was replayed. The multi-file experiments actually sent the scheduled retries. Both designs count failed calls. Human review, transfers, model load, local search, temporary file diagnostics and extra checks are outside these totals. The worker accepts some methods on local containers such as append and sort beyond those listed in the prompt. It also disallows some otherwise valid Python. Scores measure behavior under that worker and the stated signature and output rules.

To reproduce the summaries from recorded verdicts without executing generated programs, run these commands at the repository root.

```sh
python3 -B -m unittest discover -s quality/round19
for f in quality/round19/*.sha256; do shasum -a 256 -c "$f" || exit 1; done
python3 -B -m quality.round19.report logic_check
python3 -B -m quality.round19.report projects_check
python3 -B -m quality.round19.feedback_trial feedback_dev report
```

Only digests, timings, test outcomes and synthetic fixtures are versioned. The first two cases in each primary verdict are public. An independent regrade requires new reviewed answers. Keep the [initial plan](PLAN.md), [additional validation](TRANSFER.md) and [revised experiment](FEEDBACK.md) separate when interpreting the results.

## Correct a specific failure

The [revised experiment](FEEDBACK.md) accepts both code layouts on the initial attempt. For a function that fails an example, send its attempted code, specification and the two example outcomes in one fresh request. Preserve the other function if it passes. For an invalid definition, the experiment used the original broken expression and marked both cases for replacement. The helper takes one reviewed function at a time.

```json
{
  "name": "cartons", "parameters": ["count", "size"],
  "spec": "Round the nonnegative item count up to whole cartons. Size is positive.",
  "implementation": "def cartons(count, size):\n    return count // size",
  "examples": [[[7, 3], 3], [[0, 4], 0]],
  "outcomes": ["wrong", "pass"]
}
```

Save the example as `$HOME/correction.json`. The commands below are alternatives. Only send one correction per failing module. Keep independent checks out of the request.

```sh
python3 -B -m quality.round19.correct --api < "$HOME/correction.json"
python3 -B -m quality.round19.correct --api --short < "$HOME/correction.json"
```

[Off with explicit feedback](../../results/2026-12-12/lab-19/feedback_dev/summary.json) recovered two projects from 36 earlier tasks. The fixes for host names with ports and overlapping tiles passed six new cases. [On 16 new projects](../../results/2026-12-12/lab-19/feedback/summary.json), the score rose from 10 to 11 in 84.42 → 104.20 seconds. This missed the two-project requirement.

[Short with the identical five correction requests](../../results/2026-12-12/lab-19/short_dev/summary.json) solved 12 in 186.46 seconds, with 512 reasoning tokens and a 1,536-token total cap per retry. It recovered counting faults after the last reset and distributing overflow riders across buses. It missed the save-queue repair that Off found. A further caller check exposed a shuttle error shared by all policies. The two Short gains passed those [extra cases](../../results/2026-12-12/lab-19/short_dev/files.json). This 16-task set is development evidence for Short. Only public outcomes on the first answer selected retries. The correction was a single alternative to the fresh rewrite, never another unbounded loop.

### Independent Short result

The [final 16-project bank](../../results/2026-12-12/lab-19/reasoning/summary.json) was reserved for [the Short protocol](THINKING.md). The joint request solved 4/16. The conditional correction solved **11/16** with all four original successes retained. One request per visibly failing function meant 12 more calls across 11 projects. All 12 showed a reasoning signal. None hit the token cap. Rechecking the 11 patches after a file round trip gave 330 passing primary checks and [33 further passing caller checks](../../results/2026-12-12/lab-19/reasoning/files.json).

| Measure | Joint patch | Joint patch plus Short on failure |
| --- | ---: | ---: |
| Complete projects | 4/16 | 11/16 |
| Public passes missing a hidden case | 1 | 2 |
| Requests | 16 | 28 |
| Model time | 88.97 s | 328.90 s |
| Grading time | 1.65 s | 2.29 s |
| Total | 90.61 s | 331.19 s |
| Median per project | 5.48 s | 25.01 s |
| Complete projects per measured hour | 159 | 120 |

The extra time worked out to 34.37 seconds per additional complete project. Short corrected pickup inside an open time slot, historical alarm counts, session expiry ordering, unequal layer heights, elapsed chapter time and a payout tie. The seventh fix returned a string where the first function had returned a list. Two plausible answers still failed hidden tests and three more failed visible checks. The secondary checks cannot prove correctness for all inputs.

This is a selective accuracy option for a developer stuck on a particular bug. It reduced throughput by about 25% compared with moving straight to the next ticket. Extra compute, feedback and a fresh request changed together on this set. The exact Off comparison used the previous 16 projects. Neither result establishes faster production work. To replay these two summaries use the following commands.

```sh
python3 -B -m quality.round19.reason_trial report --label short_dev
python3 -B -m quality.round19.reason_trial report --label reasoning
```
