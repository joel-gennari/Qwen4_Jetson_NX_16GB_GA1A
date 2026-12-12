# Round eleven · model comparison

**Hypothesis.** The shared IQ2 table will reduce total generation time on three longer coding tasks. The five-block replay variant may save additional time. Compare A (T7), B (T7 with the [shared table](../../dot-experiment/round11/README.md)) and C (B plus the [replay kernel](../../dot-experiment/replay/README.md)). Keep one 32K slot, 1,024 physical batch, T7 settings, fixed Q8 depth three, 512-node graphs and standard MAXN. Use the original synthetic prompts with greedy seed 1, thinking off and prompt caching disabled. Never execute the answers.

Run the six short coding and two editing controls once per arm before its first long task. For the longer tasks use stock A/B/C, tiles C/A/B and sphere B/C/A to balance order across arms. Consecutive tasks on one arm may share a loaded server. Check each server's maps, routes, exit code and telemetry. Require exactly the recorded T7 answers, stops and token counts, including two known truncations. Both edit ASTs must match. Compare pooled generation and wall rates on the three long pairs, checking each task individually. Require ≥1% pooled generation improvement over A with higher wall throughput, at least two faster long cases, ≤2% regression on short coding and editing rates, and at least 1,850 MiB available throughout before considering a longer qualification. Evaluate each change separately. Defer deployment until independently confirmed on repeated workloads with quality and memory checks.

Use the [preflight and one-second guard](../../AGENTS.md#run-jetson-experiments-safely) on every isolated run. Stop on failed checks or incomplete requests. Roll back by ending the isolated process and restarting the saved profile with the original libraries. No installed files or power settings change.

## Reproduction

Build and check the two probes and private libraries first, using the paths in [compare.py](compare.py). Copy [run](run) and the comparison client into a fresh directory such as `round11` in the runtime root on a matching device. Reuse the previously verified synthetic prompts and T7 answer files from `lab-07/t7` for parity. Confirm no other work, idle 32K boost and matching hashes. Save the active profile before pausing chat. Run from the Jetson runtime root with an unused output directory and normal chat stopped. This runner is for a previously serving board. It restarts the same server when it exits.

```sh
umask 077
nohup bash round11/run fresh-model >fresh-model.log 2>&1 </dev/null &
```

Review the dispatch log, entries for the loaded libraries, individual guard exits, telemetry and final SSH and chat health. Keep the server logs private. From the Mac run `bash jetson/round11/collect fresh-model NEW_DIRECTORY` to copy only numbered JSONL metrics, CSV samples and exit files including the overall `exit` to a fresh local directory. The [report](report.py) compares answer hashes, stops, token counts, routes and both edit checks against the [T7 reference](../../results/2026-12-12/lab-07/t7/).

```sh
python3 -B jetson/round11/report.py results/2026-12-12/lab-11/model
```

For a separate [dispatch check](dispatch), verify both new kernels appear during an actual synthetic coding request. Compare symbols with the [T7 trace](../round8/README.md). Require calls to both kernels before attributing any gain to the combined path. No throughput or answer scoring during tracing. Use the same preflight, fresh filenames and one-second guard. As in round eight, Nsight deliberately interrupts isolated generation. Restart the saved profile afterwards and verify the loaded libraries and chat health.

```sh
nohup python3 -B tune/monitor.py capture.csv bash round11/dispatch trace-fresh >capture.log 2>&1 </dev/null &
```

The [shared build receipt](../../results/2026-12-12/lab-11/shared.sha256) covers the generated IQ2 sources and candidate library. The [combined receipt](../../results/2026-12-12/lab-11/combined.sha256) covers the additional replay source, object and combined library. T7 uses the [original receipt](../../dot-experiment/round7/qualification.txt).

## Results · 12 December 2026

[All 33 requests](../../results/2026-12-12/lab-11/model/) matched the T7 reference text, route, token count and stop reason. Both edit ASTs matched on all three arms. Each arm generated 2,808 tokens on three long prompts, 1,949 on six short coding prompts and 540 on two edits. Two short cases still hit the token cap and the stock answer still has a known error. This comparison checks reproducibility. It cannot establish correctness on new tasks.

| Build | Sustained tokens/s | With overhead | Long wall seconds | Short coding tokens/s | Edit tokens/s | Peak °C | Minimum MiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A · original T7 | 44.97 | 42.46 | 66.14 | 43.26 | 60.11 | 49.28 | 2,178 |
| B · shared selectors | 45.83 | 43.48 | 64.58 | 43.94 | 60.73 | 49.38 | 2,156 |
| C · shared plus replay | 46.04 | 43.68 | 64.29 | 44.09 | 60.70 | 49.41 | 2,185 |

The [summary](../../results/2026-12-12/lab-11/model/summary.json) pools the full generated count divided by summed generation seconds. Individual server rates can differ because of first-token accounting. All rates in the table are pooled, including edits. Wall time includes prompt processing on a loaded model. Some requests followed a server reload while others reused a warm server. No request reused prompt tokens. Each longer task ran once per build in rotated order. Small differences may vary across runs.

**Decision.** B improved all three long generation rates, with 1.91% higher pooled generation and 2.41% higher wall throughput than A. C gained 2.37% and 2.87% over A respectively. The incremental gain from C over B was only 0.45% in generation, below the 1% screen. Advance B for independent repeat testing on fresh coding, editing and quality cases. Keep T7 in service. Neither build reached 50 sustained tokens/s.

## Dispatch confirmation

The [separate three-second trace](../../results/2026-12-12/lab-11/operators.tsv) of C recorded 1,206 launches of `fused2048` and 1,133 of `five_blocks`. The profiler started 33 seconds after launch. The [guard](../../results/2026-12-12/lab-11/dispatch.csv) observed 48.41 °C peak and at least 2,030 MiB available. These counts establish that both new kernels ran during generation. All comparison rates above come from unprofiled requests.
