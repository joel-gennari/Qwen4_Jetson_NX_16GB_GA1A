# Round 84 · Four output rows per warp

After the [probe](../../results/2026-12-16/lab-84/probe/score.json), test only the isolated four-row gate/up kernel. A 7% reduction of a kernel taking 14.66% of trace time suggests roughly 1% shorter generation, if other costs stay fixed. Keep boost72 installed. A is down72/full. B is the fresh link with only the verified grouped15 dispatch changed. Same IQ1_M, depth four, MAXN, 32K slot, batch 1,024, greedy, seed 1, no thinking or cache reuse. Use three pairs AB, BA, AB.

Apply [Round 71 gates](../speed71/PLAN.md) with the 29 recorded cases, three [new signatures](bundle.py) and one independent two-file caller choice after each group. Require exact answer, stop, route, prompt, generation and draft parity on the 32 tasks, the expected two short cutoffs only, all new functions parsed and all three caller choices correct and matching. No execution of responses. Check both dispatch paths. Require two wins per trio and higher pooled generation and request rates for each trio and overall, combined ≥51 tokens/s, less than or equal to 2% generation loss on short and edit groups, ≥1,850 MiB available. Report first text separately. The caller choices check reading only. Leave functional multi-file quality and verified fixes per hour separate from these timing cases.

[Run](run) with a fresh [bundle](bundle.py) after the idle and manifest checks. Use one-second monitoring, stop on guard or parity failure and restore the original profile and service. Verify SSH, memory, health, maps, exits, dispatch and idle slot afterwards. Qualification only admits the candidate for further checks. Keep the control if any gate fails.

## Decision · 16 December 2026

**Keep boost72.** The [candidate](../../dot-experiment/group84/README.md) won all six long jobs and both trios on generation and wall throughput. It missed the predeclared three-caller requirement. Both engines gave the same partial response on the second choice, reaching the 16-token limit. This establishes a delivery failure, with no evidence of a numerical regression. Do not promote it or reinterpret that cutoff after seeing the scores.

| Measure | A · boost72 | B · four rows |
| --- | ---: | ---: |
| Long generation tokens/s | 52.5117 | 53.2357 |
| Including request overhead | 49.3802 | 50.0140 |
| Median first text, seconds | 1.097 | 1.093 |
| Short generation tokens/s | 50.93 | 51.58 |
| Edit generation tokens/s | 59.07 | 59.75 |
| Independent caller choices | 2/3 | 2/3 |
| Lowest available RAM, MiB | 2,054 | 2,074 |
| Peak temperature, °C | 49.062 | 48.968 |

The [paired report](../../results/2026-12-16/lab-84/comparison/summary.json) gives **1.379% higher generation throughput**. Same 5,647 tokens in 107.538 vs 106.075 s, about 1.00 ms saved per pass. All 32 primary reply hashes, stops, routes and counts matched. The two historical short cutoffs, groups and bisect, remained. All new signatures parsed. Both arms had the same three caller hashes, including the [control cutoff](../../results/2026-12-16/lab-84/comparison/3.caller.json) and [candidate cutoff](../../results/2026-12-16/lab-84/comparison/2.caller.json). All these prompts are now used. A future reconsideration needs fresh independently scored work with enough delivery budget and separate functional checks. Timing prompts do not establish correctness or fixes per hour.

Reproduce the saved decision with `python3 -B -m jetson.speed84.report results/2026-12-16/lab-84/comparison`. For a repeat build a new private trial using `python3 -B -m jetson.speed84.bundle NEW_DIRECTORY CANDIDATE_DIRECTORY_NAME CANDIDATE_SHA256`. Use an unused lowercase name directly under the runtime root for the new bundle and the qualified four-row directory name under dot-experiment for the second argument. Check inputs and launch the bundled run script from the idle runtime root per the [device procedure](../../AGENTS.md#run-jetson-experiments-safely). Inspect all exits and restore before collecting only counters, telemetry and hashes.
