# Round 134 · Independent ISTA repair check

The [20 historical repairs](../ista131/README.md) identify regressions. Use these six newly authored problems to check whether a recovery also preserves first attempts on different projects. Freeze the candidate and scoring rules before inference. Keep the first run for each configuration, even if a request fails. Once the matched trial starts, reserve no cases here for a later independent comparison.

| Helper | Requirement | Oracle | Independent reference |
| --- | --- | --- | --- |
| `pulse_ring` | Simultaneous state transitions with cyclic neighbors | Shifted vectors | Indexed updates into a copy |
| `divide_cents` | Exact weighted apportionment with stable ties | Fractional deficits | Integer remainders |
| `pass_price` | Minimum ticket cost for unordered travel dates | Enumerate pass starts | Prefix costs |
| `dial_target` | Integer circular median, including ties | Directed modular distances | Shorter arc via absolute distance |
| `relay_ends` | Reachability at an exact step count | Enumerate walks | Reachable sets |
| `roll_count` | Ordered outcomes with unequal dice | Enumerate rolls | Sum counts by total |

## Method

Run `python3 -B -m unittest discover -s quality/ista134 -v` at the repository root. The [tests](test_repairs.py) verify separation of examples, helper inputs and caller inputs after reversing the caller transformation. The Mac sandbox checks the handwritten reference implementations against every expected outcome. Each supplied broken implementation passes its example and fails both hidden banks. A skipped sandbox test leaves that qualification incomplete.

Use `from quality.ista134 import tasks, cases`. Both functions verify the [freeze](freeze.json). Export only `json.dumps(tasks())` as the six requests in order. Keep the [oracles](repairs.py), references, examples with grading records and hidden checks off the device. The public prompt includes just one checked caller example per question. The [existing scheduler](../ista110/plan.py) renders the same specialist guidance as the workstation. Hold Short thinking at 512 tokens, total output at 1,024, greedy seed 1 and cold input per case. Use the [guarded comparison](../../jetson/ista134/README.md) and the same order for each arm. Do not send feedback, retry or choose answers by grade.

On the workstation, bind each complete private response to its recorded name, finish and stripped answer digest. Inspect eligible functions before using the [restricted grader](../repair62/evaluate.py) with `check(cases()[name], row, islower_check=True)`. Never run a raw proposal. Count a solve only for normal delivery, the example and every helper and caller check without mutation. Report first-attempt solves, lost and gained cases, unsupported operations, format failures, cutoffs and time separately. There are 7,714 hidden helper checks and 2,573 hidden caller checks. The unit of comparison is the project, so there are only six paired observations. Keep this result separate from the 20-task regression and long-window timing.

## 18 December 2026 · All six used

The [matched first attempts](../../results/2026-12-18/lab-134/validation.jsonl) used 32K with 512-token batches on both sides. The [existing profile](../../results/2026-12-18/lab-134/before-grades.json) passed 5/6 in 107.42 seconds. The [short repair schedule and zero penalty](../../results/2026-12-18/lab-134/after-grades.json) passed 6/6 in 100.07 seconds. No prior solve was lost. The gain was `pass_price`. Both arms delivered all six functions with no cutoff. No grader feedback reached the model. Keep these six projects out of future independent tests.
