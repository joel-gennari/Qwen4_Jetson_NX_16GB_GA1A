# Round 97 · ISTA decode profile

[Speed project](../../ista/README.md) · [Matched throughput control](../ista96/README.md)

**Hypothesis** — ISTA spends much of its extra generation time in mixed-format expert projections. Compare CUDA node timings on IQ1_M and ISTA IQ2_S with their original PLEs. Keep the Round 96 down72, Q8 draft depth four, r6, 2,048 context, batch 128, cold stock coding task, greedy seed 1 and thinking off. Measure two seconds during generation following the digit smoke. Nsight ends each synthetic request early. No quality or speed claim uses these traces.

**Decision** — Require matched library and weight checks, mappings, successful smoke, coding route, observed generation throughout capture, complete repeated decode passes, clean guard and restoration. Discard partial passes. Rank by summed GPU time per pass, checking launch dimensions and counts before naming a projection. Treat overlaps and gaps separately. Use the unprofiled Round 96 timing for throughput. Investigate ambiguous launches separately before attributing costs.

**Rollback** — Use the [device procedure](../../AGENTS.md#run-jetson-experiments-safely) and attached gateway only on the idle reference. Keep every model workload inside the one-second guard. Stop at 75 °C or below 1,200 MiB available. Restore the original 32K profile on exit, confirm health, release the experiment lock, restore the gateway and verify r88. Keep logs, raw profiles and credentials private.

## 17 December 2026 · Decision

**Start with IQ3_S down.** Its 15 recorded launches per pass alone took 15.47 ms. The next largest generic expert paths are fused IQ2_XS gate/up (nine launches, 7.56 ms) and IQ3_S gate/up (seven, 6.43 ms). IQ3_XXS down was much smaller (two, 1.81 ms). Benchmark alternatives against the original generic path with identical math and real dimensions. Continue to measure the elapsed time of complete passes.

[Trace comparison](../../results/2026-12-17/lab-97/retry/summary.json) · [Control receipt](../../results/2026-12-17/lab-97/retry/0.json) · [ISTA receipt](../../results/2026-12-17/lab-97/retry/1.json)

| Average per pass | IQ1_M | ISTA IQ2_S | ISTA extra |
| --- | ---: | ---: | ---: |
| Unprofiled, six long tasks (ms) | 73.357 | 115.712 | 42.355 |
| Traced, one decode window (ms) | 76.76 | 119.72 | 42.96 |
| Time inside the 40 expert windows (ms) | 25.17 | 48.76 | 23.59 |
| Time outside those windows (ms) | 51.59 | 70.96 | 19.37 |
| Recorded gate/up kernels (ms) | 15.33 | 24.91 | 9.58 |
| Recorded down kernels (ms) | 9.08 | 22.12 | 13.04 |
| All recorded kernels (ms) | 70.56 | 108.89 | 38.33 |
| Elapsed time without a recorded kernel (ms) | 6.21 | 10.83 | 4.62 |
| Complete intervals | 25 | 15 | |
| Minimum available MiB | 3,383 | 1,455 | |
| Peak °C | 47.843 | 47.843 | |

The expert windows explain about 55% of the traced difference. Closing that part alone would still fall short of the [speed target](../../ista/README.md#qualification). Inspect dense projections next. The ISTA `mul_mat_vec_q` launches totalled 22.69 ms, including 11.10 ms at Q8_0 grid X 4,096 and 7.12 ms at IQ4_XS grid X 6,144. The control uses other kernels for similar operations. Compare the corresponding tensor shapes and dispatch before estimating a saving. The 15,520-block output projection took 3.85 vs 5.57 ms. From its end to the next radix launch took 9.37 vs 11.44 ms. That interval includes draft activity, other kernels and gaps. It does not isolate DFlash2.

### Reading the trace

[Analysis](report.py) uses consecutive `top_k_radix_init` starts, discards both edges and requires 40 ordered `topk_moe_cuda` and `moe_weighted_reduction_f32` pairs plus one output projection per interval. Expert windows run from router end to reduction start. They include preparation, kernel execution and gaps. The table shows overlapping breakdowns. Add either inside and outside times or kernel and untraced times to recover the whole pass. No recorded kernel intervals overlap. Untraced time can include unrecorded GPU work, transfers or waiting. The two models produced different streams. The same elapsed window after launch cannot guarantee the same token positions. This short diagnostic cannot establish sustained throughput.

The deployed CUDA library uses `down71` for the three down72 variants, `grouped15` for IQ2_XXS gate/up and `iq1_gate` for IQ1_M. For generic `mul_mat_vec_q_moe` the first template argument identifies the format. A fused launch has grid 256 × 8 and a non-fused down launch 1,024 × 8, both with blocks 32 × 5 for five positions. Every observed ISTA expert matched the [layer map](../../ista/layers.csv). Two down kernels lack trace rows in every ISTA interval, at layers 17 (IQ3_S) and 38 (IQ2_S). The first eight control intervals lack a layer 16 gate/up and a layer 19 down row. Their surrounding routers and reductions were present. Window timing includes these gaps. Kernel sums omit them and use the full interval count, with no imputation. Review the shape replay before relying on absolute operator totals.

### Procedure and failed attempt

Use Nsight Systems 2024.5.4 on the qualified device. Run `python3 -B -m unittest discover -s jetson/ista97` locally and `python3 -B -m jetson.ista97.bundle "$scratch/run97"` in disposable space. Copy the bundle to a fresh private directory under the runtime. The generated launcher preserves the [Round 96 checks](../ista96/run) and adds a bounded-memory hash check and owner router checks. From the runtime root use `nohup bash run97/run pair profile 2048 128 4 Q8_0 >run97/pair.log 2>&1 </dev/null &` after idle and safety checks. Allow time for gateway verification after the owner server is healthy. Check all exits, health, mappings, profile, lock, slot and gateway independently. Use a new output name and log on every attempt.

The [first control attempt](../../results/2026-12-17/lab-97/pair/exit) stopped before SQLite export. The client treated the expected cancellation event at the end of profiling as a request error, interrupting the export. Peak 47.5 °C, minimum 3,335 MiB. Restored the reference and retried both arms from scratch. [Capture](capture.py) now checks for streamed content spanning the trace and a corresponding server cancellation before accepting that event. Both digit smokes passed. Both profiler exits, monitored arms and the [restoring launcher](../../results/2026-12-17/lab-97/retry/exit) returned zero. Verified the original idle 32K boost72, r88 mappings, checksums, empty trial port, free lock and gateway with both authenticated checks and both anonymous denials.

For offline rescoring keep the two numbered SQLite exports private outside the repository. Save only the matching numbered JSON, JSONL, CSV and exit receipts and the overall exit in a fresh results directory next to lab-96, following the lab-97/retry layout. From the checkout run `python3 -B -m jetson.ista97.report "$private" results/2026-12-17/lab-97/retry`. The report rechecks the original smoke status, prompt digest, configuration, trigger markers, recorded geometry, guards and layer types.
