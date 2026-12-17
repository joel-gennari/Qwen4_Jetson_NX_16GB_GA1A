# Round 104 · ISTA dense projection diagnostics

**Hypothesis** — The [Round 97 trace](../ista97/README.md) showed 11.10 ms of Q8_0 MMVQ at grid X 4,096 and 7.12 ms of IQ4_XS at grid X 6,144. Can the [dense inventory](../../ista/dense.csv) explain those launches after the expert optimizations? Confirm the actual input width, output rows, Q8_1 activation stride, grid and block before choosing a dense replay. Remeasure expert and residual time on one isolated ISTA build. This diagnostic does not establish a throughput gain.

**Control** — Use the last accepted isolated ISTA build, including the qualified IQ3_S down path. Pin its full manifest, commands and enabled gates before compiling. The private diagnostic sibling changes only the five-position host launch site. Repeat the Round 97 cold stock coding request after the digit smoke with r6, 2,048 context, batch 128, Q8 depth four, the existing template, greedy seed 1 and thinking off. Capture two seconds of CUDA graph nodes during decode. Nsight deliberately terminates the request.

**Acceptance** — Require a clean guard and restoration, verified weights, library mappings, dispatch and smoke, plus at least two complete intervals and both dense types. A single host record for a full GPU launch key supports attribution. Ambiguous or unobserved shapes stay unresolved. Require a unique match and a supported layout before testing an operator. Treat counts and kernel durations as recorded lower bounds. Keep the [unprofiled control](../../ista/README.md) for throughput claims.

**Rollback** — Follow the [device procedure](../../AGENTS.md#run-jetson-experiments-safely) on the awake, idle reference with its attached gateway. Preserve the owner profile, both control libraries and all manifests. The launcher verifies the previous build and runtime, takes the lock, stops only the verified idle gateway and server, then monitors one compilation and one capture separately. The guard stops at 75 °C or below 1,200 MiB available. The exit trap restores the model, releases the lock, restarts the gateway and checks r88 and the idle slot. Verify recovery independently. Restart rotates gateway credentials.

## Capture and interpretation

The [counter](counter.inc) records only non-ID, five-position Q8_0 and IQ4_XS shapes after launch parameters are calculated. It never reads tensor names, values or addresses. Each distinct tuple is emitted once per type during host setup or graph construction. A seventeenth shape of either type emits an overflow marker and invalidates the measurement. Host observations do not count CUDA graph replays.

The [report](report.py) matches the quantization and five-position template plus all six grid and block coordinates to the private SQLite trace. It counts actual recorded GPU calls within complete passes only. Multiple host layouts that share a key stay together under `ambiguous`. Never divide their aggregate duration among individual layouts. `weight_stride` is in weight blocks, `activation_stride` in Q8_1 blocks per position including padding, and `output_stride` in floats. Use these observed values in the next synthetic replay.

As in Round 97, one interval runs from a radix initialization to the next. The first and last fragments are discarded. Intervals lacking 40 ordered router and reduction pairs and a single following output projection are counted separately and excluded. Each visible expert must agree with the [layer map](../../ista/layers.csv). Missing nodes stay in the interval timing but out of the operator sums. `router_to_reduction` includes preparation and any gaps. `post_head_to_radix` includes drafting and waits. These intervals overlap the kernel breakdown. `other_recorded_ms_per_pass` ranks recorded kernels outside the expert windows, five-position dense MMVQ and output projection. Untraced time need not be idle.

## Offline preparation

Run `python3 -B -m unittest discover -s jetson/ista104` and `python3 -B -m jetson.ista104.check "$private"`. The latter expects the Round 99 qualification.txt, commands.txt and mmvq.cu together outside Git. It checks the pinned source, verifies that removing the observer and includes recovers the original bytes, and tests a Round 100 gate insertion. The local tests also compile the observer with synthetic host inputs, check the cap and validate synthetic traces with both gates.

Generate a fresh bundle from the checkout. Set the control to the qualified sibling directory name. Set the receipt and commands variables to the SHA-256 digests of its full/qualification.txt and full/commands.txt. Include exactly one `--gate FORMAT MODE` per enabled gate using the retained mode. Omit disabled gates. The following example assumes both are enabled.

```sh
python3 -B -m jetson.ista104.bundle "$scratch/run104" \
    --control "$control" --receipt "$receipt" --commands "$commands" \
    --gate IQ2_XS "$xs_mode" --gate IQ3_S "$iq3_mode"
```

After idle preflight transfer only that bundle to a fresh owner-only directory directly under the runtime. From the runtime root use `nohup bash run104/run trace >run104/trace.log 2>&1 </dev/null &`. Keep all raw traces, model and build logs, original commands and binaries private. Inspect exits, dispatch, guard readings, profile, lock, ports, process maps, gateway smoke and service state before collecting results.

For offline analysis keep 0.sqlite in a private directory outside Git. Collect only the synthetic receipts 0.json, 0.jsonl, 0.exit, 0.csv, verify.csv, link.csv, exit, geometry.json, control.json, parent.sha256 and qualification.txt in a fresh evidence directory. From the checkout run `python3 -B -m jetson.ista104.report "$private_trace" "$evidence"`. Review the aggregate and any missing calls before saving the summary.

**Retry** — Keep each failed attempt with its exit, telemetry and reason. The [Round 97 cancellation handling](../ista97/capture.py) accepts an end-of-window stream error only alongside verified shutdown. Require complete export and zero profiler exit before using a trace. After any failure verify recovery and correct the cause. Generate a new bundle and directory for a retry. Never reuse a diagnostic library or overwrite the previous capture.

## 17 December 2026 · Preflight deferral

The [first verification](../../results/2026-12-17/lab-104/preflight/verify.csv) completed with 2,151 MiB available at minimum and 47.625 °C peak. The slot had become active by the cutover check. The launcher exited before installing its restoration trap, stopping a service, building a library or profiling. No arm or restoration exit file was produced. The model PID was unchanged, the lock released and the trial port stayed closed. An additional check now verifies the idle server, attached gateway, connected clients and terminal before hashing as well as under lock before cutover. Retry with a new directory only after the owner session clears.

## 17 December 2026 · Retry and limited result

A fresh, monitored clone of Round 103 ran at 2K, batch 128, depth four and r6 with the original prompt and settings. On all 20 radix intervals Nsight lacked a layer 2 reduction marker. The planned full breakdown failed. No expert window or elapsed speed claim follows from this capture. The guard minimum was 1,496 MiB and maximum 47.218 °C. The owner model, router, gateway, lock and ports recovered.

For a separate, post hoc [dense count](../../results/2026-12-17/lab-104/trace/dense.json) repeat the report with `--dense-only`. This requires 40 routers, 80 matching expert projections in order, a following output head and the complete [dense inventory](../../ista/dense.csv) of five-position unfused calls in **every** interval. Require unique shapes and non-overlapping recorded times. Count missing reductions and leave their durations unknown.

The largest group was 80 Q8_0 launches at 256 → 8,192 per pass (11.091 ms). Strides were 8 weight blocks, 16 activation blocks and 8,192 output floats. The second was 18 IQ4_XS launches at 2,048 → 12,288 (7.121 ms). Test Q8_0 independently first. These are summed GPU durations under instrumentation. Only paired model trials can establish throughput.
