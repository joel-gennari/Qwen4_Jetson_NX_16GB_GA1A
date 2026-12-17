# Round 126 · Verify the thinking harness on the faster build

**Hypothesis** — The [Round 124 CUDA build](../../jetson/ista124/README.md) should preserve the six previously graded [Round 114](../ista114/README.md) specialist 512 repairs, including the scheduling failure. Use those exact cold prompts, one checked example, identical depth, 2K context, batch 128, route, sampler and 1,024 total tokens. Repeat the two digit smokes before the six requests. Keep only answer hashes and counters. Do not execute, store or regrade proposals.

**Acceptance** — Require the same smoke and answer hashes or digit values, input and output token counts, stops, thinking signals and routes, all retained dispatch markers, pinned libraries and successful recovery. Any mismatch prevents carrying the grade over for that case. Report generation and wall time separately. A single replay of used tasks can check parity only. No new speed or independent quality claim.

**Rollback** — Follow the [idle checks and recovery](../../AGENTS.md#run-jetson-experiments-safely) on the awake owner with its attached gateway, one monitored model, loopback only. Stop at 75 °C or below 1,200 MiB available. Discard the isolated process and verify the original boost72 profile, hashes, r88 maps, slot, lock, gateway and SSH. Leave the owner configuration unchanged.

## First-pass coding results across the three earlier trials

[Matched first attempts](../../results/2026-12-18/lab-126/matched.json) · [Rounds 111 and 112](../ista112/README.md#matched-results-across-the-two-unseen-sets) · [Round 114](../ista114/README.md)

| Setting | GA1A solved | Total seconds | ISTA solved | Total seconds |
| --- | ---: | ---: | ---: | ---: |
| Direct Off | 11/20 | 100.75 | 12/20 | 114.36 |
| Specialist 512 | 11/20 | 345.34 | 19/20 | 389.60 |

Use `python3 -B -m ista.repairs --all-first` to rescore the three original banks. The command rejects repeated IDs and checks original grades, signal errors and summaries. Exclude development, extra examples, retries and the CUDA replay. The times include requests and grading, excluding setup and human review. All use the earlier ISTA build. Specialist 512 produced more correct ISTA solutions in one attempt. Direct Off had the highest verified throughput on both models. Changing the prompt and thinking allowance together cannot isolate either effect. This post hoc summary of short synthetic helper repairs has limited relevance to larger projects.

## Reproduce parity

Use `python3 -B -m unittest discover -s quality/ista126` then `python3 -B -m quality.ista126.bundle "$scratch/replay126"`. Transfer only that new bundle into a private directory directly below the idle runtime. Launch from the runtime root via `nohup bash replay126/run parity >replay126/run.log 2>&1 </dev/null &` with the earlier device procedure. After checking restoration, collect only verify.csv, 1.csv, 1.json, 1.jsonl, 1.exit and exit. Run `python3 -B -m quality.ista126.report "$parity"` on those files locally.

## 18 December 2026 · All six visible answers matched

[Replay counters](../../results/2026-12-18/lab-126/parity/summary.json) · [Prior grades](../../results/2026-12-17/lab-114/repairs/grades.json)

The faster build preserved every stripped answer hash, count, stop, thinking signal and route. Both digit checks passed. The earlier grades still apply to these six visible functions, including the scheduling mistake. No responses were executed. The replay generated 3,713 tokens in 92.90 seconds and took 108.46 seconds with requests, **39.97 and 34.23 tokens/s** respectively. Startup took 25.07 seconds. Minimum available RAM 1,633 MiB, peak 48.562 °C. The original owner, gateway, maps, checksums, lock, ports and SSH passed after recovery.

The model accepted 2,621 of 4,344 proposals (60.3%) here versus 4,169 of 6,040 (69.0%) on the [long generation benchmark](../../jetson/ista124/README.md). At depth four, these counts imply about 85.54 versus 83.40 ms per pass. Lower proposal yield is worth examining. The prompts and thinking settings both differed, so this comparison cannot assign the rate difference to thinking. A separate controlled experiment should report accepted tokens per pass on each workload before changing the draft policy.
