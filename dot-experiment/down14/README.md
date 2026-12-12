# Reuse IQ2 down weights across five verifier positions

The [route histograms](../../results/2026-12-12/lab-13/reuse/counts.jsonl) suggest roughly 24 distinct experts per 40 assignments. They do not record how often each individual expert recurs. Test whether pairing two assignments to the same expert saves enough decode work to pay for grouping. Keep every routed activation, scale, output address and half-warp reduction. Compare with the actual [five12](../five12/README.md) kernel at 512 → 2,048 on IQ2_XS and IQ2_S.

| Mode | Computation | Block |
| --- | --- | --- |
| 0 | Unchanged five12 | Five warps over positions |
| 1 | Shorter arithmetic expansion of sign bits, no grouping | Same as five12 |
| 2 | Shorter sign expansion plus weight reuse | Four warps over adjacent row pairs |
| 3 | Same as mode 2 | Eight warps over adjacent row pairs |

The [builder](build.py) separates alternating sign bits and uses two constant multiplications to distribute each group of four into byte lanes. Integer carries land outside the selected bits. Check all 256 sign bytes. Reuse the two pinned selector functions to generate a second independent accumulator using the same decoded weights. The [pairing kernel](pair.cuh) scans 40 IDs, pairing consecutive occurrences of each nonnegative expert. A third occurrence starts another pair. Negative IDs get zero output. One thread per assignment writes its own two-word descriptor. The down kernel reads the 320-byte plan. Include the extra launch and all grouping work in every timed iteration. A future model trial would need isolated, stream-safe scratch space compatible with CUDA graph replay.

## Decision rule

The [probe](probe.inc) uses five positions with eight unique IDs per position in the timed layouts. At 24 distinct IDs, one occurs five times, two occur three times, eight occur twice and thirteen occur once. This gives twelve pairs and sixteen single assignments. The 40-distinct layout tests the entire overhead with no reuse. Shuffle expert labels, position order and route order. Also check a padded layout with eight distinct experts and a padded layout with negative IDs, both using ID stride nine and doubled activation stride. Require all 1,966,080 comparisons per pass to match finite control values bitwise.

Use seeds 141113 and 141719. For each format, timing layout and pass, rotate order through four warmups and twenty measured rounds of eight launches per mode. CUDA events report integer nanoseconds per iteration. The [scorer](score.py) selects the fastest mode per format on the first pass with at least 5% lower median at 24 distinct IDs and no increase at 40. Retain mode 0 for a format with no qualifying mode. Require the selected changes to pass again on the second seed without reselection. Require at least 5% lower weighted time at 24 on both passes, weighting XS and S medians 3:1 for the 24 and eight layers in the [inventory](../../portability/baseline.json). Mode 1 alone would support only the arithmetic change. Compare modes 2 and 3 with mode 1 to judge the incremental value of reuse and layout together. Keep the existing backend if the gate fails. Passing only warrants a separate model trial.

## Run and restore

Run `python3 -B -m unittest discover -s dot-experiment/down14` locally. Follow [preflight and isolation](../../AGENTS.md#run-jetson-experiments-safely). Copy build.py, pair.cuh, probe.inc and score.py to a fresh runtime dot-experiment/down14 beside five12/five and round7/bench. From the runtime root use the [guarded wrapper](../../jetson/round12/probes) and new destinations with idle boost.

```sh
umask 077
nohup bash round12/probes fresh-down14 down14 >fresh-down14.log 2>&1 </dev/null &
```

Check stage exits, telemetry, scorer and restored SSH/chat health. End the isolated process to roll back. This probe uses synthetic data and changes no model, serving library, clock or power setting. Keep generated files, logs and binaries private.

## Isolated linker

[Both seeds](../../results/2026-12-12/lab-14/down14/probe.txt) passed parity. Four-warp pairing reduced IQ2_XS time 13.58% and 11.26% at 24 experts, 1.74% and 1.69% at 40. Its sign-only control saved 1.90% and 2.01% at 24. Leave IQ2_S on five12 because pairing increased its fully distinct time 4.74% and 4.68%. The resulting XS and S weighted saving was 9.96% and 8.21% at 24 and 1.27% and 1.24% at 40. These are synthetic kernel timings.

Copy [link.py](link.py) beside the probe and use `python3 -B dot-experiment/down14/link.py dot-experiment/down14/probe.txt` only within a guarded isolated trial from the runtime root. The linker checks the generated probe sources, both scores, the [iq13/full](../iq13/README.md) receipt and files, its command file, the reused verify13 stripe object and the CUDA pool header. The only new dispatch is the non-fused five-position IQ2_XS down shape with eight routes, 256 experts and a 32-lane warp. All other paths retain the previous backend.

The pinned runtime indexes both `ctx.stream()` and `ctx.pool()` by device and current stream number. Inside the existing quantization allocation's scope, allocate 40 separate `int2` elements from that pool. Enqueue the route planner followed by the down kernel on that same stream. Each graph replay writes all descriptors from current device IDs before reading them. The nested plan releases before the outer buffer, satisfying the pool's stack order. The plan has no global pointer, host staging, synchronization or cross-stream dependency. This relies on the pinned backend's usual graph lifetime and stream ordering for pooled allocations.

Check `sha256sum -c qualification.txt` in the newly created `dot-experiment/down14/full` directory. Confirm actual pairing and down kernel launches on graph replay, matched output hashes and proposal counts against iq13, sustained throughput, edits, guard telemetry and SSH/chat recovery. Limit library loading to that isolated process and exit it to revert.
