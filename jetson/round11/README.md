# CUDA graph boundaries during T7 generation · 12 December 2026

**Keep 512-node chunks.** The [round eight generation trace](../round8/README.md) contains 522 positive gaps directly between graph launches. Together they span 3.073 ms of 2,948.785 ms, or **0.104%**. The next speed experiment should target GPU work during verification. This offline analysis uses the original three-second sample. It does not measure a new tokens/s rate.

## Decision

The hypothesis was that launch boundaries leave enough of the GPU timeline empty to justify testing another chunk size. Compare the duration of gaps between adjacent distinct graph launches to the full span of recorded GPU activity. Require at least 5% before pursuing chunk changes for that reason. Check synchronization overlap separately. Discard the report to roll back. No model run or configuration change is needed.

The [aggregate report](summary.json) covers 96,332 kernels and 7,041 copies from the synthetic coding request. There are 176.594 ms of gaps across all recorded CUDA activity (5.99%). Only 11.550 ms (0.39%) lie between nodes in the same graph. The other large gaps usually border explicit transfers. A CPU thread spent 2,588.575 ms in stream and event synchronization within the span, but only **22.777 ms** (0.77% of the span) coincided with gaps. Most of the wait overlapped recorded GPU work. Adding that wait to GPU time would count the same interval twice.

## Where to look next

The following groups of consecutive graph launches occur between explicit transfers. The mean includes the small gaps inside each group. The table omits groups cut off by capture boundaries. A host-to-device copy is marked H2D, and a device-to-host copy D2H.

| Likely phase | Launches per group | Following copy | Complete groups | Mean ms per group | Share of span |
| --- | ---: | --- | ---: | ---: | ---: |
| Draft cache injection | 1 | H2D 32,768 B | 38 | 0.525 | 0.68% |
| DFlash2 draft | 2 | D2H 32,768 B | 38 | 6.676 | 8.60% |
| Target verification | 14 | D2H 3,973,120 B | 37 | 67.297 | 84.44% |

Phase names are inferred from the [pinned source](../../snapshots/2026-12-12-boost/upstream), copy sizes and kernel families. The speculative implementation injects target features, decodes the draft and reads a selector lattice. The target then evaluates the anchor and three draft positions. Each complete 14-launch group contains 40 `mul_mat_vec_q_moe` calls and is followed by a copy the size of four 248,320-entry float logits rows. The other two groups contain zero such calls. The trace has no explicit phase tags. Group counts are not generated token counts.

For a separate CPU follow-up, instrument the preparation of both 32 KiB host-to-device inputs. Gaps between a 32 KiB readback and the next 32 KiB upload sum to 52.836 ms. Gaps from the single-launch group to a 32 KiB upload total 39.082 ms. Of the combined 91.918 ms, 90.018 ms elapsed before the next copy API began. Time the host intervals around draft batch assembly, selector readback and target input setup before changing transfer code. Identical sizes do not prove that the data are identical. A copy at either end of a gap does not establish the cause.

## Reproduce locally

Use the private SQLite export from [the original capture](../round8/profile) with CUDA node tracing. Keep the database outside Git. Run from the checkout root with Python 3.10 or later.

```sh
python3 -B -m unittest discover -s jetson/round11
python3 -B jetson/round11/timeline.py "$TRACE_DIR/cuda.sqlite" | diff -u jetson/round11/summary.json -
```

[The analyzer](timeline.py) opens the database read-only and correlates GPU activities to runtime calls. Every transfer belonging to a graph counts as a graph node. Gaps span the end of one activity to the start of the next, excluding leading and trailing capture time. Percentages use the first activity start through the last activity end. Synchronization overlaps are intersections of intervals. The analyzer requires the round eight schema, one process and one device, unique runtime correlations and non-overlapping GPU activities. Concurrent streams with overlapping work require different accounting. The profiler adds overhead and this brief sample covers one prompt. No gap is guaranteed recoverable.
