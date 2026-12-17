# Round 110 · ISTA and GA1A repair harnesses

## Decision before generation

**Hypothesis** — Looking for a counterexample to the broken function and tracing the caller may improve the number of repairs passing all checks. Short reasoning may help identify edge cases, but an intermediate budget may win on time. [Earlier choice questions](../ista108/README.md) could not test either effect on written functions.

Use six new development projects. Give each model the same seven conditions on every project. Compare direct Off to the [existing specialist guidance](../../portability/workflows.py) and to the [counterexample prompt](plan.py). For each guided prompt test Off, 256 and 512 thinking tokens. Rotate condition order by project. Compare one variable at a time. Freeze a distinct eight-project confirmation bank before the first inference. Never provide either model with hidden tests, expected answers beyond the single example, or other proposals. Keep retries and tools disabled.

Hold greedy seed 1, presence penalty 1.5, contract template, r6 coding route, 2K slot, 128 batch, depth four Q8 and 1,024 total tokens constant. Verify rendered input fits, cold cache, normal completion, reasoning signal, loaded mappings and dispatch. Allow 120 seconds per request. The [Round 108 runtime](../ista108/README.md) compares GA1A IQ1_M with ISTA IQ2_S on the [Round 107 library](../../jetson/ista107/README.md). Run GA1A first in development, ISTA first in confirmation. Same MAXN setup. No production configuration changes.

**Scoring** — Count a first attempt only if one whole plain or fenced function with the correct signature passes the example, every hidden helper and separate caller check without mutation. Inspect all final synthetic functions locally before the [restricted Mac grader](../repair62/evaluate.py), using the reviewed islower option. Never execute free text or reasoning. Include cutoffs and failures. Record any unsupported constructs separately. Count all request and grading seconds for verified fixes/hour. Exclude setup, startup, transfer and human review. Times describe this workload only.

**Selection** — For each model rank conditions with matching thinking signals by completed solves, then fewer delivery failures, then lower request plus grading time. Freeze both winners. Test both winners on both models plus guided 512 as a common control on all eight untouched projects, deduplicating conditions. Always include guided Off for a low-latency reference. Compare each model's locked winner, then matched prompts and budgets. Require more held-out solves and more verified fixes/hour for a combined win. If only one metric improves report the tradeoff. Treat all results as small development samples. No automated promotion.

**Recovery** — Use the [idle-device procedure](../../AGENTS.md#run-jetson-experiments-safely). Preserve active sessions. Check clients, maps, profile, hashes and lock, use the one-second guard at 75 °C or below 1,200 MiB, and restore the previously awake owner model, release the lock and restore the gateway. Recheck SSH, ports, r88, smoke and manifests. Keep all synthetic proposals private and retain only accounting, hashes and aggregate grades.

## Reproduce

Use the [local tests](test_repairs.py) to verify the authored reference repairs and confirm each broken version fails. The [development freeze](dev.json) records both bank digests and the public development schedule. Never put references, answer keys, or test inputs into a device bundle.

From the project root, run `python3 -B -m unittest discover -s quality/ista110`. For a fresh lab name use `python3 -B -m quality.ista110.bundle "$scratch/NAME" dev`. Transfer only those files to a fresh owner-only directory under the Jetson runtime, follow the [checked procedure](../../AGENTS.md#run-jetson-experiments-safely) and from that runtime run `nohup bash NAME/run repairs >NAME/run.log 2>&1 </dev/null &`. Check exits, load receipts, owner recovery and telemetry. Keep private responses and logs outside Git.

Collect only the numbered CSV, JSON, JSONL and exit receipts, verify.csv and exit in the evidence directory. Keep the numbered .private responses in an isolated owner-only Mac directory. For each index use `python3 -B -m quality.ista110.report "$results" dev --private "$private" --inspect 0` (then 1) to inspect every distinct eligible function without executing it. The review normalizes whitespace and comments via AST rendering. After review, use `python3 -B -m quality.ista110.report "$results" dev --private "$private" --reviewed` once. The command writes grades.json and prints the summary. Omit both flags to recompute the report from receipts and grades alone.

## 17 December 2026 · Development

[Summary](../../results/2026-12-17/lab-110/repairs/summary.json) · [Restricted grades](../../results/2026-12-17/lab-110/repairs/grades.json)

| Guidance and thinking | GA1A /6 | GA1A request s | ISTA /6 | ISTA request s |
| --- | ---: | ---: | ---: | ---: |
| Direct Off | 4 | 20.88 | 6 | 23.61 |
| Specialist Off | 4 | 25.01 | 6 | 28.54 |
| Counterexample Off | 6 | 23.18 | 3 | 42.57 |
| Specialist 256 | 6 | 60.34 | 6 | 74.74 |
| Counterexample 256 | 6 | 61.61 | 6 | 71.26 |
| Specialist 512 | 6 | 82.87 | 6 | 108.96 |
| Counterexample 512 | 6 | 96.73 | 6 | 102.96 |

Both models finished all requests with expected reasoning signals and no cutoffs. ISTA delivered three invalid whole responses with the counterexample prompt and thinking off. GA1A direct missed overlapping spans and exhausted the grader's CPU budget on a name collision. GA1A specialist Off missed overlapping spans and line splitting. There were no unsupported constructs. Six problems were too few to separate the four thinking conditions by solves.

## Round 111 · Frozen confirmation

[Selection](selection.py) · [Schedule](confirm.json) · [Selection procedure](lock.py)

Test whether the development selections generalise on the eight reserved problems. Compare ISTA direct Off with GA1A counterexample Off and give each model the other setting too. Include specialist Off and specialist 512. Reverse the model load order and preserve the same grading, timing, decision and recovery rules. The confirmation digest matches the original reserve digest. Run the same bundle and report commands using confirm in place of dev. The one-time lock command `python3 -B -m quality.ista110.lock` generated the checked-in selections from the development summary. Do not regenerate them for a replay.

### Secondary retry replay

Specified after development and before reading any confirmation answers. Keep the primary first-pass comparison intact. For the selected Off attempt, check delivery and run only the visible example in a separate restricted process after private inspection. If either fails, substitute the already collected specialist 512 attempt on that task. Do this at most once. The second request was independent, cold and received no feedback. Never use hidden tests to select an answer. Charge the example-only check, both requests and both full grading times where a retry occurs. This is an offline replay, separate from live retries. No effect on deployment or worker permissions.

Run `python3 -B -m quality.ista110.retry "$results" --reviewed-private "$private"` after inspection and grading. To repeat from public receipts only, omit the flag and private path.

## 17 December 2026 · Confirmation results

[First attempts](../../results/2026-12-17/lab-111/repairs/summary.json) · [Grading evidence](../../results/2026-12-17/lab-111/repairs/grades.json)

| Condition | GA1A /8 | Request s | Verified/h | ISTA /8 | Request s | Verified/h |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Selected independently | 5 | 33.70 | 526 | 7 | 41.54 | 601 |
| Direct Off | 7 | 31.52 | 788 | 7 | 41.54 | 601 |
| Counterexample Off | 5 | 33.70 | 526 | 6 | 51.48 | 417 |
| Specialist Off | 7 | 35.75 | 695 | 7 | 36.62 | 679 |
| Specialist 512 | 6 | 125.87 | 171 | 8 | 151.26 | 190 |

The first row repeats the two preselected entries. The development winners met the combined win rule in favour of ISTA. The estimated rates extrapolate very short runs and include grading. GA1A's selected prompt lost two solves against its own direct result. With identical direct prompts both solved seven and GA1A was faster. Turning on 512 with specialist guidance gave ISTA all eight. Under that same setting GA1A missed partial bytes and lock ownership. Neither model had a cutoff, unsupported construct or signal mismatch. ISTA delivered three invalid whole responses, two with the counterexample prompt and one direct.

[Secondary replay](../../results/2026-12-17/lab-111/repairs/retry.json) with the preselected starts raised ISTA to 8/8 with one retry and GA1A to 7/8 with three. As a post hoc check, [starting both direct](../../results/2026-12-17/lab-111/repairs/direct_retry.json) gave both 8/8 with one retry each. GA1A used 49.71 seconds of requests and ISTA 59.35. Add `--matched-direct` to the replay command for this check. The public example caught every selected functional failure here. It can miss regressions in other projects. This small study supports testing a conditional budget, and cannot establish a general model ranking. All 14 tasks are used.
