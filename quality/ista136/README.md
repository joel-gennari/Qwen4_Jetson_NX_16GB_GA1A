# Round 136 · Repairs in larger Python packages

Can ISTA fix both stages of a batch service without changing neighboring functions? The [previous study](../ista135/README.md) used three short files per project. Here each [synthetic fixture](fixture.py) has eight files and the request explicitly selects six, totaling 12,118 to 12,228 bytes. Four projects form the development set. Two independent business rules are held back for confirmation.

Every package uses the same service structure. An incoming row parser and a settlement policy each have one defect. The request names both Python modules first, then the service caller, a rules document, an archive exporter and the schema validator. The rules specify both function contracts and the request provides one checked service example. The preview module and package initializer stay local. Existing functions in the target files include legacy calculations that differ intentionally from production rules.

The archive exporter exceeds the older per-file excerpt cap of 4,000 bytes. Only that supporting file is clipped in the excerpt comparison. Both editable functions, the caller and all essential rules remain in view. The [trial](../../jetson/ista136/README.md) tests whether the model can coordinate edits in a larger context with relevant competing code. It does not test discovering files, repairing a clipped function or generalizing to a different project layout.

## Frozen checks

| Set | Package | Required behavior | Ingest | Policy | Caller |
| --- | --- | --- | ---: | ---: | ---: |
| Development | Freight | Reconcile out-of-order revisions and charge for started excess-weight blocks | 525 | 1,364 | 1,025 |
| Development | Outages | Merge touching interruptions and apply per-outage grace and penalty rates | 515 | 1,023 | 799 |
| Development | Royalties | Aggregate signed adjustments and round each creator's share separately | 521 | 1,705 | 1,301 |
| Development | Courier | Include both depot legs and partition ordered journeys into days | 497 | 1,364 | 1,137 |
| Confirmation | Metering | Reconcile wrapped counters and find a peak over complete windows | 503 | 1,364 | 1,113 |
| Confirmation | Invoices | Apply payments oldest first and charge per outstanding balance | 525 | 1,023 | 769 |

The [development](freeze.json) and [confirmation](held.json) digests bind the prompt order, paths, source trees, inputs and expected outputs. Development has 11,776 checks and confirmation has 5,297. Each total includes the public service example per project. The [check generator](projects.py) uses disjoint row inputs for individual ingest checks and caller checks. Separate policy checks cover intermediate inputs directly. Count a project once regardless of its number of checks.

## Offline verification

Run `python3 -B -m unittest discover -s quality/ista136` on the Mac. The [handwritten controls](test_projects.py) use different algorithms from the expected-value generators. All six fully corrected pairs passed. The six broken pairs and all twelve one-sided corrections failed the service checks. A skipped sandbox test leaves the controls unverified.

Render only the approved fixture inputs from `quality.ista136.tasks(held=False)`. Keep the generator, checks, reference fixes and proposals private during inference. After reviewing both proposed edits and applying them on a disposable copy, pass the complete resulting file dictionary to `quality.ista136.grade(name, files, held=False)`. Set `held=True` only for the separate confirmation run.

The grader checks the exact file set and rejects changes outside the two named functions. It requires the original signatures and uses the [restricted Mac grader](../README.md) to test each function, then both inside the fixed service caller. Preserve input values and meet the expected result type and value on every check. Never import edited modules. The grade covers the service calculation and source preservation. It does not execute package imports, archive I/O or the dashboard.

## Separate confirmation after the first six projects

The [fresh bank](fresh.py) uses the same package layout and scoring rules with two new business problems. The [separate manifest](fresh.json) freezes both ordered projects and all expected checks before inference. Do not count the six earlier projects again as independent results.

| Package | Required behavior | Ingest | Policy | Caller |
| --- | --- | ---: | ---: | ---: |
| Help desk | Preserve arrival ties in a single-server queue and select the nearest-rank wait percentile | 540 | 1,705 | 1,206 |
| Ferry | Combine bookings by group and minimize two-group departures under a capacity limit | 508 | 1,364 | 1,093 |

These 6,416 checks include one public caller example per project. The [handwritten controls](test_fresh.py) use a forward queue simulation and a two-pointer packing algorithm. The independent oracles evaluate previous work across possible queue starting points and exhaustively enumerate legal boat assignments. Both complete controls passed and all six broken or one-sided controls failed their caller checks.

Use `quality.ista136.fresh.tasks()`, `fresh.counts()` and `fresh.grade(name, files)` separately from the earlier banks. Keep the same review, disposable application and restricted execution requirements. The local test command above includes these controls.
