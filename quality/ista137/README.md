# Round 137 · Independent caller feedback on larger repairs

The [previous paired study](../ista136/README.md) missed ten ferry caller checks despite an applicable patch. Can one concrete failing caller example help ISTA repair a similarly subtle bug while keeping earlier successes?

## Frozen projects

Each project has eight files. The request names two existing Python modules and four supporting files, a total of 12,041–12,135 bytes. The setup reuses the [batch service template](../ista136/fixture.py) with three path layouts, corresponding import changes and varied placement of the requirements among the supporting files. The caller stays first among supporting files. All tasks use the same two-stage architecture. Target discovery, package loading, integration with a real service and end-to-end archive processing are outside this test.

| Set | Package | Required behavior | Hidden first | Hidden second | Hidden caller |
| --- | --- | --- | ---: | ---: | ---: |
| Development | Orchard | Aggregate by day and choose a bounded number of nonadjacent harvests | 511 | 1,364 | 1,080 |
| Development | Dispatch | Consolidate numbered slots and minimize peak load across consecutive shifts | 515 | 1,364 | 1,064 |
| Development | Antenna | Resolve signed site votes and maximize the minimum distance between relays | 524 | 1,364 | 1,028 |
| Development | Ledger | Collapse consecutive account runs and find the shortest qualifying signed sum | 528 | 1,364 | 1,012 |
| Confirmation | Supplies | Merge enabled offers and find the fewest cartons for an exact order | 512 | 1,705 | 1,345 |
| Confirmation | Broadcast | Resolve replacements and cancellations and find the longest span under a distinct-channel budget | 502 | 1,364 | 1,116 |

The [development](freeze.json) and [confirmation](held.json) manifests bind the ordered request fixtures, six visible caller checks per project and hidden checks with separate hashes. There are 36 visible calls and 18,262 hidden checks across six projects. The example in each prompt, visible inputs, hidden first-function inputs and hidden caller inputs have disjoint raw row lists within that task. The second function also receives separate direct tests on intermediate values. Each project counts once.

## Review and scoring

Use `quality.ista137.tasks(held=False)` for development and `held=True` for independent confirmation. Export only the selected synthetic prompts. Keep the [oracles](projects.py), grades, checks and controls on the Mac. Review generated diffs before applying them to disposable copies. Never import candidate modules.

- **Visible verification.** Pass the reviewed complete file map to `verify(name, files, held=False)`. The [verifier](../ista137/__init__.py) checks scope, embeds the two reviewed functions in the original caller and uses one [restricted Mac worker](../grade.py). The worker reports only comparison outcomes. To identify an actual integer answer without changing worker privileges, the verifier checks each visible input against each integer from −16 through 64. Those repeated comparisons cost verification time and count as no extra test cases. For an ordinary wrong answer only the first failing visible input, expected integer and observed integer can go into feedback. If the actual value cannot be identified, the message reports a mismatch. Unsupported operations, input mutation and invalid edit scope get fixed messages. Six passes give empty feedback.
- **Hidden scoring.** Call `grade(name, files, held=False)` separately, after deciding what to retain from visible evidence. Preserve first attempts and score repairs separately. Never use hidden grades to trigger a retry, construct feedback or pick a winner. The [shared grader](../ista136/__init__.py) checks the exact file set, surrounding source, signatures, both functions independently and the unchanged caller. Check all statuses and totals against `counts(held=False)`.

Run `python3 -B -m unittest discover -s quality/ista137` on the Mac. [Independent hand-written controls](test_projects.py) passed all six complete projects. Every broken and one-sided version failed both visible and hidden caller checks. During offline validation, one one-sided Dispatch repair passed all six initial visible checks. Changing the last visible shift limit from one to two exposed the duplicate-slot bug. The visible digest was updated before inference. The project and hidden checks stayed fixed. A skipped sandbox test leaves these controls unverified.

## Fresh challenge for the expanded verifier

The [challenge manifest](challenge.json) covers three additional projects with 13,111 hidden checks. Each has six original visible scenarios and a separate legal alphabet for the [expanded verifier](expanded.py). The [challenge bank](challenge.py) extends the hidden caller and second-function tests to five-entry inputs. Short examples alone can miss interactions between successive decisions.

| Project | Required state or decision | Hidden first | Hidden second | Hidden caller |
| --- | --- | ---: | ---: | ---: |
| Exchange | Consolidate quotes and plan trades with a sale fee and one-day cooldown | 530 | 2,336 | 1,976 |
| Packing | Consolidate consignments and minimize crates under exact capacity constraints | 511 | 1,588 | 1,304 |
| Tollway | Expand repeated gates and choose landings with one optional coupon | 522 | 2,336 | 2,008 |

Use `challenge.tasks()` to render the projects and `challenge.grade(name, files)` for independent scoring after review. The [hand-written controls](test_challenge.py) use different algorithms from the expected-value generators. All three complete pairs passed. Every broken or one-sided pair failed both the original visible scenarios and the hidden caller checks.

## Expanded caller verification

The six curated examples per task let two [incorrect solutions](../../results/2026-12-19/lab-137/first-grades.json) through. Keep that result. The second experiment adds small batches from three legal row types per project. The [enumerator](expanded.py) covers all ordered batches of length one to three crossed with each setting. It excludes examples and previously included inputs. The [six-project grid](grid.json) contains 1,001 cases including the original 36. The [three unseen projects](grid-new.json) have 486, including 18 curated cases. The row sets are disjoint from hidden ingest and caller inputs. They use the same handwritten expected-value rules, so a shared specification error could still affect both.

A failing integer comparison gets a bounded equality probe only on the first failing visible input. A resource limit invalidates the entire batch. In that case replay up to 32 small visible inputs individually in the restricted worker, stopping at a reproducible limit. Without a witness, send only a generic diagnostic. A batch with zero credited passes after a limit does not imply that every input failed. All 36 complete, one-sided and broken controls passed the expected acceptance or rejection checks. Use these sets only to reproduce the [study](../../jetson/ista137/README.md).

## Intermediate outputs

A further development check uses the same visible caller inputs for the three challenges. Test the first module directly on each distinct row sequence, with a list-valued expected result, before grading the complete calculation. The 45 additional checks per project can expose an ordering error that the downstream function ignores. The separate exception diagnostic preserves a recognized exception type and the failing visible input. It does not return a stack trace or arbitrary exception text. This diagnostic was introduced after the first attempts. Keep it separate from the three-project confirmation.

The [offline controls](test_expanded.py) include a deliberately misordered list that satisfies the caller but fails intermediate verification. Run `python3 -B -m unittest discover -s quality/ista137` on a supported Mac.
