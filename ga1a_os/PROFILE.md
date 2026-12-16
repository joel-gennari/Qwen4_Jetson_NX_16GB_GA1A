# Round 83 · Where a boost72 pass goes

16 December 2026 · Orin NX 16 GB · MAXN · Qwen4-35B-A3B IQ1_M · [GA1A OS step 1](../GA1A_OS.md#1-account-for-a-pass)

**Start with verification.** It occupies 84% of the observed interval. During a normal coding pass the smaller DFlash2 model proposes four tokens. Qwen4 evaluates five positions together. Depending on the accepted prefix we get one to five outputs. The [six coding requests](../BARE_METAL.md) averaged 3.857 outputs per pass including initial tokens, **73.376 ms per pass** and **19.023 ms per output**. The server runs locally on the Jetson. The router and Mac are outside these timings.

## A pass under the profiler

| Exclusive category | Measured ms | Share | Estimated ms at the six-request rate |
| --- | ---: | ---: | ---: |
| Qwen4 verification kernels | 64.764 | 83.96% | 61.61 |
| DFlash2 draft kernels | 6.141 | 7.96% | 5.84 |
| Time before the next CUDA call starts | 3.597 | 4.66% | 3.42 |
| Remaining gaps after the call starts | 1.655 | 2.15% | 1.57 |
| Draft cache injection kernels | 0.514 | 0.67% | 0.49 |
| CUDA copies, explicit and inside graphs | 0.462 | 0.60% | 0.44 |
| **Total** | **77.134** | **100%** | **73.38** |

The last column applies the [observed shares](../results/2026-12-16/lab-83/trace.json) to 73.376 ms, assuming they transfer across prompts and profiling overhead is proportional. Individual values are rounded. **Only part of one coding reply was traced.** No uniform slowdown was established.

- **Matched control.** Separate fresh servers ran the same warm-up and then the uncached 116-token stock prompt. Both reproduced the original hash, stop, route, 821 outputs, 198 passes and 622/792 accepted drafts. [Unprofiled](../results/2026-12-16/lab-83/control.jsonl) generation took 14.568695 s (73.579 ms/pass), first text 1.022 s and request 15.591 s. [With delayed tracing](../results/2026-12-16/lab-83/profile.jsonl) these were 14.911313 s (75.310 ms/pass), 1.019 s and 15.930 s. Generation took **2.35% longer** in this pair. That difference includes run variation. The partial window has its own mean.
- **Boundaries.** Nsight Systems CUDA node tracing captured 98 complete intervals between the ends of 99 target readbacks, each 5 × 248,320 float32 scores. Median 76.477 ms. The [analyser](trace.py) infers phases from ordered computation, host transfers and 40 expert routing calls in verification. It rejects overlaps, unexpected phases and missing correlations. On 97 passes there were 1, 2 and 14 graph launches. The first analysis rejected pass 61 because draft and target used 2,685 direct kernels. Rechecking the same database with both launch paths retained that 93.757 ms pass. No outlier trimming.
- **Gaps.** The two largest gaps before calls end at 40 KiB uploads, 1.562 ms after a 40 KiB readback and 1.223 ms after injection. Another 0.544 ms falls between target readback and a 20-byte upload. These boundaries cannot identify sampling, scheduling, driver or application costs individually. Synchronisation calls span 66.234 ms, of which only 0.634 ms falls in the gaps. All of it is already counted. The two gap rows contain the **5.253 ms of unresolved time**.
- **Memory.** Per pass CUDA recorded 5,007,360 bytes to host, 138,857 bytes to device and 2,151,941 device-to-device. They exclude implicit weight reads within kernels. The memory-controller rate and hardware counters were unavailable to the experiment account. Process-wide major faults rose from 298 to 16,526 during the matched requests. The profiler changes the process environment. Attribution to a specific mapping, storage stalls, actual DRAM traffic, cache hits and sustained clocks remain unknown. The GPU reported 918 MHz at both request boundaries.

## Where verification spends time

These times are **inside** the 64.764 ms target row. The [full kernel list](../results/2026-12-16/lab-83/trace.json) includes the smaller operations. Calls there are totals across the window.

| Kernel or group | Calls per pass | ms per pass |
| --- | ---: | ---: |
| [grouped15](../dot-experiment/group15/README.md), fused IQ2_XXS expert gate and up | 32 | 11.305 |
| [down71](../dot-experiment/down72/README.md), expert down projections | 24 XS, 8 S, 8 XXS | 5.484 + 1.871 + 1.787 |
| single2048 | 30 | 6.082 |
| mul_mat_q_few, Q5_K | 120 | 4.584 |
| Gated delta network | 30 | 4.512 |
| iq1_gate | 8 | 4.120 |
| stripe2048 | 1 | 3.843 |
| mul_mat_q_few, Q8_0 | 111 | 3.478 |
| Three quantize kernels combined | 493 | 1.743 |
| Flash attention main kernel | 10 | 0.968 |

## What could move 52.57 tokens/s

Hold yield fixed and use the estimated shares above. Divide 3,857 by the remaining milliseconds per pass. Each row is an independent scenario. None is a measured improvement.

| Change | Estimated ms saved | Generation tokens/s |
| --- | ---: | ---: |
| Remove every explicit and graph copy | 0.44 | 52.89 |
| Reduce grouped15 duration by 10% | 1.08 | 53.35 |
| Remove every gap, including useful host work | 5.00 | 56.41 |
| Reduce all verification kernel time by 10% | 6.16 | 57.39 |
| Reduce all verification kernel time by 15% | 9.24 | 60.14 |

The zero-cost rows are deliberately unrealistic. Minimal Linux still has value for installation and memory headroom. This trace gives no basis for assigning gaps to Linux services. At unchanged yield **60 tokens/s needs 9.09 ms saved per pass**. Increasing accepted tokens per pass is a second, independent lever.

**One next experiment.** In a standalone probe compare the qualified [group15 mode 5](../dot-experiment/group15/build.py) with four output rows per warp instead of [two](../dot-experiment/group14/group.cuh). More rows could amortise selector loading and reuse activations, at the risk of register pressure. Keep the plan, alignment checks, pairing and accumulation order per output fixed. Require two seeds, finite bitwise parity including padding, at least 5% faster weighted and both 24-distinct patterns, and no slowdown for fully distinct routes on either seed. Stop on failure. Discard the probe on exit. Only a passing probe earns the [isolated paired model checks](../GA1A_OS.md#2-test-one-improvement). Keep boost72 installed.

## Accepted prefixes

[Separate request logging](../results/2026-12-16/lab-83/positions.jsonl) on boost72 reproduced all six coding and three edit answer hashes, routes, stops and proposal counts. No candidate engine was tested and no answer was executed. These are used timing tasks. A hash match establishes replay consistency only.

| Group | Proposal sequences | At least 1 accepted | At least 2 | At least 3 | At least 4 | Total accepted |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Long code | 1,464 | 1,270 | 1,107 | 954 | 846 | 4,177 / 5,856 |
| Edits | 36 | 33 | 33 | 29 | 29 | 516 / 690 |

Every code sequence offered four tokens. In 194 passes the first proposal failed. In 846 (57.79%) all four survived. The fourth therefore contributed about 0.58 outputs per pass. Changing depth would change the work and potentially the prefixes. The six requests delivered 5,647 tokens in 107.326 generation seconds and 113.344 request seconds with logging enabled. Do not promote that run as a new speed baseline.

The edit route also uses n-gram lookup. Thirteen sequences were longer than four. The first run stopped at cart because a naïve log sum counted 424 proposals and 319 accepts against server totals of 376 and 271. Three checkpoint restores replayed the accepted prefix plus one correction (22, 3 and 23 tokens). The [parser](capture.py) now requires that exact immediate replay and counts only the original proposal. A fresh guarded retry passed all nine requests. Never apply the four-proposal pass formula to edits.

## Long inputs and first text

The [long-context checks](../results/2026-12-16/lab-83/context.jsonl) used the [synthetic facts fixture](../quality/snapshot52/client.py) with no snapshots. Each fresh input requested one digit. An immediate follow-up requested three facts, with a 48-token limit. Both returned the correct 14-token array. These are different requests, one observation per size. They illustrate retained-prefix latency without measuring the benefit on an identical cold follow-up.

| Fresh input | First text | Reused on follow-up | New input | First follow-up text | Follow-up complete |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 20,000 | 55.626 s | 20,000 | 44 | 0.669 s | 1.016 s |
| 28,000 | 77.715 s | 28,000 | 44 | 0.646 s | 0.994 s |

Fresh prompt processing ran near 360 tokens/s. The [one-second samples](../results/2026-12-16/lab-83/guards.json) bottomed at 1,685 MiB available during the long-input arm, only 485 MiB above the experimental stop threshold. Peak temperature was 49.781 °C. Keep one job at a time. Preserving a valid prefix matters for repeat work. Reducing decode time alone would leave most of the fresh wait intact.

## Reproduce

Run the offline tests first. The retained evidence is sufficient to recheck totals and parity. Raw server logs, Nsight files, task bundles and model answers stay private.

```sh
python3 -B -m unittest discover -s ga1a_os
python3 -B -m ga1a_os.baseline
```

For a live repeat follow the [device procedure](../AGENTS.md#run-jetson-experiments-safely) and [file checks](../GA1A_OS.md#3-prepare-one-package) first. Require a trusted idle reference board, one 32K boost72 server, the qualified runtime, Nsight Systems with CUDA graph node tracing and space for private traces. The first slot read can wake the model. Recheck the idle state after wake. A repeat temporarily stops chat. From the source root with a fresh lowercase name, for example in a POSIX shell on the Mac, run

```sh
umask 077
work=$(mktemp -d)
tag=$(basename "$work" | tr '[:upper:].' '[:lower:]_')
python3 -B -m ga1a_os.bundle "$work/kit" &&
ssh jetson "cd ~/qwen4 && mkdir -m 700 $tag" &&
scp -qr "$work/kit/." "jetson:qwen4/$tag/" &&
ssh jetson "cd ~/qwen4 || exit 1; umask 077; nohup bash $tag/run >$tag/run.log 2>&1 </dev/null &"
```

[run](run) checks the manifests and lock, guards each arm separately and restores the original profile's service on exit. Keep the one-second 75 °C and 1,200 MiB guard. The [launcher](../jetson/round11/compare.py) checks the loaded paths. All arms use the same boost72 engine, MAXN, Q8 DFlash2 depth four, greedy, thinking off and batch 1,024. The 24-token warm-up precedes each arm. The two stock arms aim to start the request at 34 seconds from client startup. Nsight Systems 2024.5 starts tracing after 42 seconds to skip loading and prefill. If no complete intervals remain, reject the trace. The checks option repeats the position and context arms only in a fresh bundle. The context option repeats just the long-input check. No snapshots or save endpoints are used.

Inspect each phase exit, dispatch, telemetry and the final exit. Verify the original profile, hashes, loaded paths, health, idle slot, trial port release and SSH. After restoration analyse the private database on the board with the bundled script.

```sh
ssh jetson "cd ~/qwen4/$tag && umask 077 && python3 -B trace.py results/cuda.sqlite >results/trace.json"
```

For this run the control and profile phases succeeded before the first positions check stopped the job. The second bundle ran checks only. Its corrected analyser read the original CUDA database. Keep only reviewed aggregates from successful phases plus [guard summaries](../results/2026-12-16/lab-83/guards.json) and failure reasons. Do not retry into a used output directory.
