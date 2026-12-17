# Round 109 · Concise ISTA guidance at fixed Short

[Round 108](../ista108/README.md) gained five strict solves with Short, but lost three valid response formats. Test whether a short task-specific check followed by the original final output rule helps the model deliver the right result. For patch choices test a boundary, for maths verify the quantity, and for logic organise the alternatives into disjoint cases. This compares the compact prompt as a whole. Length, content and instruction order are not independently identified.

Use the six previously reserved tasks plus [four fresh logic problems](study.py). All ten are unseen before this experiment. Alternate guided Short and compact Short in both orders over ten pairs. Use exactly the [previous setup and rollback](../ista108/README.md) with ISTA only. Hold the contract, seed, routing, 512 thinking and 768 total budget fixed. Keep all prompts and grades independent of observed answers, with no retries or tools. Grade strict whole answers on the Mac. Count normal stops only and charge invalid formats and cutoffs separately. Check thinking signals on every request.

A gain of two or more strict answers with no extra delivery failures, no signal mismatches and no losses on patches or maths earns another separate test on new work. Otherwise retain the original settings. Record total request seconds for each arm. Never change the deployed model or harness on this evidence.

Run `python3 -B -m unittest discover -s quality/ista109` and `python3 -B -m quality.ista109.bundle "$scratch/NAME"`. Use the same monitored compare command, with only index 1 present. Check owner recovery before collection. Run `python3 -B -m quality.ista109.report "$results"`.

## 17 December 2026 · Reject the compact version

[Summary](../../results/2026-12-17/lab-109/compare/summary.json) · [Scored requests](../../results/2026-12-17/lab-109/compare/1.jsonl)

| Guidance at 512 thinking tokens | Patch /2 | Maths /2 | Logic /6 | Total /10 | Format failures | Request seconds |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Existing GA1A research guidance | 2 | 2 | 2 | 6 | 2 | 120.065 |
| Compact ISTA guidance | 2 | 1 | 2 | 5 | 2 | 113.513 |

The compact prompt saved 6.552 request seconds over the ten cases. It lost the conditional probability question to a format error and gained no answers. Both solved the same two logic problems. Every reasoning signal matched and all requests finished normally. The guard recorded a 1,650 MiB minimum and 49.468 °C peak. The original service, gateway and lock recovered. This used all six Round 108 reserve cases and four new ones. Retain no compact setting. The next comparison should test writing repairs and hidden caller behaviour on fresh tasks.
