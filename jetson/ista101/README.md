# Round 101 · IQ2_XS gate and up in ISTA

**Hypothesis** — [Mode 5](../../dot-experiment/ista100/README.md) saves time across nine fused pairs in five-position verification. A is the [Round 99 ISTA winner](../ista99/README.md). B adds only this gate/up path. Preserve all earlier guards, the existing IQ3_S down path and fallbacks. Verify actual gate markers, not just mapping. Keep 2K, batch 128, r6, Q8 depth four, seed 1 greedy, thinking off, cold cache and identical prompts.

**Decision** — Apply the [Round 99 comparison rules](../ista99/README.md) unchanged. Require exact parity against both the control and the frozen Round 96 ISTA responses, at least two pair wins, both pooled rates higher, three edits correct and at most 5% extra edit time. Run AB, BA, AB with fresh processes. No generated answers run.

**Rollback** — The [launcher](bundle.py) verifies both controls before the trial. Check the idle owner and lock. Use a disposable sibling directory with the [Jetson procedure](../../AGENTS.md#run-jetson-experiments-safely), monitored builds and arms. Restore boost72, r88 and the attached gateway on every exit. Never install the candidate.

## 17 December 2026 · Retain in the isolated ISTA build

[Paired results](../../results/2026-12-17/lab-101/ista101/pairs/summary.json) · [Candidate hashes](../../results/2026-12-17/lab-101/ista101/pairs/qualification.txt)

IQ2_XS mode 5 raised generation by **4.63%**. It won 37.24 → 39.00, 36.48 → 38.25 and 36.71 → 38.28 tokens/s. Each build generated 5,685 long tokens over 1,510 passes. Both accepted 4,169 of 6,040 proposals, had no cutoffs and matched all hashes against the original ISTA runs. All three edits passed. The lightest RAM margin was 1,485 MiB available and the highest temperature was 49.437 °C.

| Measure | IQ3_S down | Add IQ2_XS gate/up |
| --- | ---: | ---: |
| Long generation tokens/s | 36.84 | 38.54 |
| Including requests | 35.39 | 36.98 |
| Long request seconds | 160.64 | 153.72 |
| Median first text seconds | 0.996 | 0.984 |
| Generation ms/pass | 102.21 | 97.69 |
| Three edit seconds | 15.77 | 15.56 |

Process startup took 25–27 s per arm and is excluded from throughput. The launcher restored 32K boost72 with the original router and attached gateway. Keep this [branch](link.py) private to the experiment.

Run `python3 -B -m unittest discover -s jetson/ista101` then `python3 -B -m jetson.ista101.report results/2026-12-17/lab-101/ista101/pairs`. For a repeat generate `python3 -B -m jetson.ista101.bundle "$scratch/NAME"`. Use a fresh private directory under the runtime. After preflight run `nohup bash NAME/run pairs >NAME/run.log 2>&1 </dev/null &` and verify telemetry, mappings, exits, lock, slot and gateway independently. Use the actual bundle name as parent of the collected pairs folder.
