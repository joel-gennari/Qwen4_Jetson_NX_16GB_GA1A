# Small-input search on fresh two-file repairs

This replication tests whether the [Round 22 follow-up](../probe22/README.md#failure-detection-on-boost) catches bugs on new projects when the search space is chosen **before** generation. The hypothesis is that adding small-input search to four checks per function will increase complete repairs while retaining all control solves. Compare verified fixes per hour separately. Keep the process supervised if throughput falls. Rollback requires no deployment changes. The trial uses the existing boost server and a private client.

## Frozen comparison

[12 synthetic projects](cases.py) each contain a list measurement, an integer conversion and a read-only caller. The SHA-256 of cases.py is `bc13166aaba42c6d5b5dd678accd04b5b9fc0015970b5e49554b17a6a494d1ae`. No projects, probes or replies from this round are suitable for new independent comparisons.

- **First attempt.** Generate both functions together with thinking Off, 512 total tokens. Each project has four visible checks per function and two visible checks on the composed caller. The two caller inputs also occur in the measurement checks.
- **Four checks.** Correct each visibly failing function once. If only the caller fails, the first function already produced the right intermediate values on both caller inputs. Give the second function the failing input and expected result. Avoid replacing the first function.
- **Search.** Apply exactly the same corrections plus a second screen on projects passing every visible check on the initial attempt. Enumerate all 120 lists of length one through four over −1, 0 and 1. Try the 37 integers in 0–40 absent from the four public examples. Keep the first failing counterexample and the first passing example, or a second failure when none passed. Only failing functions get a correction.
- **Controls.** Share all first attempts and common corrections. Each retry uses the attempted definition, two visible results, the existing Short prompt, 512 reasoning tokens and 1,536 total tokens. Use greedy seed 1, presence penalty 1.5, zero prompt cache and the edit route. Both strategies get at most one retry per module, then retest the caller. Only synthetic function text and reviewed outcomes go to the Jetson. Independent grades and saved reasoning are excluded.

The primary score requires **all 110 checks per project**. Besides 10 visible checks, there are 25 held-out measurement inputs, 50 held-out conversion inputs and 25 held-out composed cases. Both policies use the same scoring data. Search probes are separate diagnostics. Report any failed probe retests even if the scoring suite passes. [Independent oracles](test_search.py) cross-check expected values for the list, integer and caller tasks.

Model and grading totals include all selected requests, even failures, and restricted grading, reassembly and any applicable search or retest. Credited patches undergo an additional file round trip outside those totals. Retrieval-to-grading gaps estimate elapsed time since the local answers file was last written, so use fresh copies without preserving timestamps. They can include transfer or scheduling delays. The correction batch mixes shared and extra requests. The gaps cannot estimate incremental human review time by policy.

## Measured result

| Policy | Projects solved | Model calls | Request + grading | Fixes/hour | Missed bugs |
| --- | ---: | ---: | ---: | ---: | ---: |
| First attempt | 4/12 | 12 | 57.49 s | 250 | 2 |
| Four checks and caller | 8/12 | 19 | 203.35 s | 142 | 2 |
| Add small inputs | 9/12 | 20 | 222.16 s | 146 | 1 |

The [942 extra checks](../../results/2026-12-13/lab-23/search/summary.json) on six initially accepted projects caught the odometer error. One more Short correction fixed it and passed the probe retest. Both policies missed the burst charge bug. No lost projects, redundant repairs, format failures or cutoffs. File verification passed for all nine credited projects. Peak temperature 47.72 °C, minimum available RAM 2,083 MiB. The two batch review gaps were 5.2 and 6.3 seconds. Human preparation and supervision time remains unknown.

Keep [Small inputs](../../chat/README.md#small-inputs) optional. The result supports looking for a concrete counterexample before spending another request. It depends on having an independent reference and a domain that exercises the bug. The browser offers all 41 integers for convenience, including the four public values that the experiment already checked.

## Reproduce

Use the [Round 21 live-client setup and guards](../budget21/README.md#reproduce). Check a healthy, idle boost installation and use fresh output directories on both machines. Keep all prompts and answers private. These commands run on the Mac checkout, with a separate Jetson dispatch after each packaging step.

```sh
umask 077
root=$(mktemp -d)
out="$root/grades"
python3 -B -m quality.search23.workflow first >"$root/first.jsonl"
bash quality/budget21/package first "$root/first" "$root/first.jsonl"

# Dispatch the package, retrieve the results and review all final definitions.
python3 -B -m quality.search23.workflow next --reviewed "$root" --out "$out" >"$root/next.jsonl"
if test -s "$root/next.jsonl"; then
    bash quality/budget21/package next "$root/next" "$root/next.jsonl"
fi

# Dispatch, retrieve and review all corrections before grading.
python3 -B -m quality.search23.workflow finish --reviewed "$root" --out "$out" >"$out/summary.json"
```

Only reviewed synthetic functions belong in the [restricted worker](../README.md). The first and next packages contain only the public request schedule and client scripts. Keep their returned `answers.private`, `rows.jsonl`, `guard.csv` and `exit` files in their respective private package directories. Record any launch failures separately.

Replay the [aggregate evidence](../../results/2026-12-13/lab-23/search/) without model calls or private replies.

```sh
python3 -B -m quality.search23.workflow report --out results/2026-12-13/lab-23/search
python3 -B -m unittest discover -s quality/search23
```

## Exploratory wider values

The initial burst_charge function selected the first positive value in a run. Every positive value in the frozen list search was 1. To distinguish the first positive from the maximum, try lengths 1–3 over −2 through 2. Exclude prior probes, public and independent grades. Only screen projects accepted on the first attempt that also passed the frozen probes. Compare with the nine credited projects above. Send one Short correction only on a new failure, then retest original grades, both probe sets and files. Require a new solve without regressions. This follow-up uses knowledge of the missed bug. Keep the frozen evidence unchanged.

The wider set added 115 disjoint lists for each of five untouched projects. [Ten of the 575 checks failed](../../results/2026-12-13/lab-23/search/wider.jsonl), all in burst_charge. One new Short request repaired the function. The [reassembled project](../../results/2026-12-13/lab-23/search/wider_final.jsonl) passed all 110 checks, the two additional screens and file verification. [Exploratory total](../../results/2026-12-13/lab-23/search/wider_summary.json) was 10/12 in 232.56 seconds, up from 9/12 in 222.16. No other project was retried. Include both list ranges in Small inputs. Test the combined policy on unseen work before drawing a broader conclusion.

Use the same private root after the main experiment and a new package. Run `python3 -B -m quality.search23.wider next --reviewed "$root" --out "$out" >"$root/wider.jsonl"`, then `bash quality/budget21/package next "$root/wider" "$root/wider.jsonl"`. Dispatch and retrieve as above. After review replace next with finish in the Python command and direct its output to wider_summary.json. Replay with `python3 -B -m quality.search23.wider report --out results/2026-12-13/lab-23/search`.
