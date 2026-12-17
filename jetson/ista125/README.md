# Round 125 · Where the remaining verification time goes

Hypothesis — After the last expert integrations the dominant remaining cost may have moved outside the custom expert projections. Use the unchanged latest qualified ISTA build in the [Round 97](../ista97/README.md) bounded stock capture. Require an idle service, correct mapped libraries and checksum, coding route, successful smoke, 2K depth four, 128 batch, matching kernel dispatch, sustained output through profiler shutdown, clean exit and restoration. Stop on the standard thermal or memory guard. No production changes.

Aggregate complete radix-to-radix intervals only, excluding both edges and requiring one output head each. Count the observed expert launches and dense groups against the expected totals. Keep any missing calls visible. No imputation. Measure transfers and time without a recorded kernel or copy separately. Report the two 40 KiB upload boundaries from the earlier controller investigation separately from other gaps. These are diagnostic timings under instrumentation. Only the unprofiled paired benchmark measures speed.

## 18 December 2026 · Split the next investigation between host and GPU

[Aggregate trace](../../results/2026-12-18/lab-125/trace/summary.json) · [Unprofiled control](../ista124/README.md) · [Controller proposal](../../BARE_METAL.md#what-to-borrow)

All 22 intervals contained the expected dispatch counts. No counted overlap. The mean interval was 85.120 ms under instrumentation, compared with 83.404 ms per pass on the unprofiled six-task workload. Different workload and instrumentation prevent attributing that difference to the profiler. Minimum available RAM was 1,575 MiB and peak temperature 47.093 °C. The stream reached the profiler stop, both exits were clean and owner recovery checks passed.

### Host boundaries

The capture recorded three 40 KiB uploads per interval. Together they occupied **0.0141 ms** of device time. Each upload correlated with an asynchronous copy on the single CUDA runtime thread. Two preceding gaps accounted for 2.785 ms of the 5.091 ms without a recorded kernel or copy. The post hoc breakdown intersects these gaps with recorded runtime API calls on that thread, clipping calls crossing either edge.

| Preceding activity | Gap ms/pass | Inside runtime calls | Outside runtime calls |
| --- | ---: | ---: | ---: |
| 40 KiB readback | 1.684 | 0.136 | 1.547 |
| k_set_rows | 1.102 | 0.042 | 1.060 |

Time outside recorded calls can include host computation, scheduling and profiler overhead. The timing alone cannot identify which tensors moved, whether CPU decisions caused the wait or how much is recoverable. The device feature path was already enabled. Instrument the selector return, target input preparation and draft input preparation with aggregate host timestamps before proposing a GPU controller. Keep token IDs and buffers private.

Holding yield fixed, subtracting both full gaps from the [paired](../../results/2026-12-18/lab-124/ista124/pairs/summary.json) 83.404 ms gives 45.1405 × 83.404 / (83.404 − 2.78544) ≈ **46.70 tokens/s**. Even subtracting every gap gives about **48.07**. These are illustrations across workloads. Reaching 50 at that yield requires 8.106 ms of savings per pass.

### GPU work

The non-output mul_mat_q_few group totals 14.719 ms across 12 format and grid combinations. The largest, Q8_0 grid X 17, accounts for 3.177 ms across 79 launches per interval. Never attribute the whole group to one projection. The separate output projection costs 5.565 ms, IQ4_XS dense 7.901 ms and Q8_0 dense 4.710 ms. The largest remaining expert group, grouped15, costs 5.187 ms. Verify shape and stride at dispatch before tuning. Consider multiple independent savings or improved draft yield. A single zero-cost grid X 17 group would still miss 47.37.

### Reproduction

Use `python3 -B -m unittest discover -s jetson/ista125` and `python3 -B -m jetson.ista125.bundle "$scratch/trace_again"` from the checkout. Follow the [capture procedure](../ista97/README.md) on the idle reference with the pinned ista124/full build. Use a new directory directly under the runtime and launch `nohup bash trace_again/run trace >trace_again/launch.log 2>&1 </dev/null &`. This runs one arm only. After restoration keep 0.sqlite outside Git. Export only the two CSV guard records, 0.json, 0.jsonl, 0.exit and exit to a fresh trace directory alongside the expected lab-124 evidence. Score with `python3 -B -m jetson.ista125.report "$private" "$trace"`. Calls and counts in the summary span the capture. Times are means per complete interval.
