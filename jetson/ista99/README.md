# Round 99 · ISTA model comparison

[Speed project](../../ista/README.md) · [IQ3_S replay](../../dot-experiment/ista98/README.md)

**Hypothesis** — The [mode 7](../../results/2026-12-17/lab-98/probe/summary.json) savings persist in full ISTA generation. A uses the frozen down72 backend. B adds only the IQ3_S five-token down path. The original dispatch handles all unsupported shapes. Both run the same IQ2_S, BF16 table, Q8 draft depth four, r6, 2K slot, physical batch 128, greedy seed 1, cold prompt and thinking off.

Run the [isolated bundle](bundle.py) once in a fresh directory on the idle reference. Pair each of the three Round 96 blocks in AB, BA, AB order. Each arm has a fresh process, digit smoke, two long coding requests and one exact edit. Do not run or store the generated text. Require library maps, dispatch, route, output digest, finish, prompt count, proposal and acceptance counts, tokens and syntax digest to agree within pairs. Require all edits correct. Accept for further isolated work only with better pooled generation and request rates, at least two long pair wins, no extra cutoffs and at most a 5% increase in pooled edit wall time. Report startup separately.

**Rollback** — The [device procedure](../../AGENTS.md#run-jetson-experiments-safely) applies. Rehash weights, check the idle attached gateway and model, take the lock, guard the build and all six arms and restore the original boost72 model and gateway on exit. Do not install a new backend or change the owner service.

## 17 December 2026 · Retain for the ISTA lab

[Full comparison](../../results/2026-12-17/lab-99/ista99/pairs/summary.json) · [Library hashes](../../results/2026-12-17/lab-99/ista99/pairs/qualification.txt) · [Scoring](report.py)

| Six long jobs and three edits | ISTA down72 | ISTA with IQ3_S |
| --- | ---: | ---: |
| Long generation tokens/s | 32.46 | 36.85 |
| Long tokens/s including requests | 31.34 | 35.41 |
| Long request time, seconds | 181.38 | 160.56 |
| Median first text, seconds | 1.001 | 0.990 |
| Generation ms/pass | 115.98 | 102.16 |
| Edit generation tokens/s | 52.60 | 54.77 |
| Edit request time, seconds | 16.08 | 15.67 |
| Available RAM low, MiB | 1,549 | 1,543 |
| Peak temperature, °C | 49.91 | 50.19 |

Long generation rose **13.53%**. Pair rates were 32.81 → 37.18, 32.13 → 36.63 and 32.39 → 36.68. The six long jobs produced the same 5,685 tokens per build, including 4,169 of 6,040 proposals accepted across 1,510 passes. All answer hashes, syntax digests, routes, token counts and stops matched one another and the Round 96 ISTA control. Each build passed 3/3 exact edits. No timing answer ran. Cold process startup took about 23–27 seconds per arm, separate from the request figures. The new dispatch and three prior variants ran in each candidate arm. The layer map implies 38/40 down matrices are eligible for the five-position path.

At this acceptance rate another 22.68 ms/pass must come out of the measured 102.16 ms to reach 47.37 tokens/s. Keep the new library isolated. This comparison covers a 2K slot and the reused timing workload. It establishes neither higher reasoning quality nor larger-context capacity.

## Rechecking

Run `python3 -B -m unittest discover -s jetson/ista99` and `python3 -B -m jetson.ista99.report results/2026-12-17/lab-99/ista99/pairs`. Keep the bundle name as the parent of the evidence directory so the grader can check the exact candidate mapping. The [linker](link.py) pins the original down72 build and the confirmed replay under the private ista98b directory. The [bundle](bundle.py) emits the same launcher for a new private directory with `python3 -B -m jetson.ista99.bundle "$scratch/NAME"`. From the runtime root after preflight use `nohup bash NAME/run pairs >NAME/run.log 2>&1 </dev/null &` with that new name. The launcher performs the guarded link before any arm. Check link, logs, mapping, telemetry and restoration before saving only the public receipt files.
