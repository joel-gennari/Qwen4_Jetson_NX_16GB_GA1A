# Count kernel entries during a complete stock request

The [first trace](../../results/2026-12-12/lab-15/dispatch/records.json) and [second trace](../../results/2026-12-12/lab-15/recheck/records.json) each contain 37 more `pair_routes` records than `reuse_down` records. Both traces are interrupted three-second samples. Test whether every expected planner and consumer enters on a complete synthetic request with the same graph configuration. Keep those historical records unchanged. This diagnostic cannot identify which unrecorded kernels executed in the original traces.

The [builder](instrument.py) verifies the [group15/full receipt](../../results/2026-12-12/lab-15/dispatch/backend.sha256), sources, object, library, command file, upstream revision and verification object. It reuses the [group15 compiler and linker checks](../group15/link.py) in a separate directory. In each of the four existing kernels, thread zero of block zero increments its own device counter and prints the sequence number before any early return. Host markers precede the two planner submissions. There are no added kernel launches, CUDA API calls, barriers, transfers or stream changes. Keep these diagnostics out of performance measurements because device printing and atomics can perturb execution.

## Success criteria

Use [compare.py](../../jetson/round11/compare.py) to run only the 1,536-token-limit stock prompt on isolated port 18094 with IQ1_M, Q8_0 DFlash2, four proposals, greedy seed 1, Off, 32K context, physical batch 1,024 and 512-node graph chunks. The [client](client.py) reuses the [reference check](../reuse13/client.py) and [recorded response digest](../reuse13/reference.json). Require coding routing, no cached prompt tokens, a normal stop, the original answer hash, 116 prompt tokens, 821 generated tokens, 792 proposals and 622 accepted tokens. This gives 198 complete verification rounds.

| Device function | Layers per round | Required entries |
| --- | ---: | ---: |
| pair_routes | 24 | 4,752 |
| reuse_down | 24 | 4,752 |
| plan14 | 32 | 6,336 |
| grouped15 | 32 | 6,336 |

Require contiguous unique serials within the measured request and positive host submissions below the device count for each planner. Missing or malformed records, changed output or insufficient replay invalidate the diagnostic. Truncated device printing can also lose records. A passing count establishes entry in this instrumented run. Check output parity separately on the uninstrumented candidate before considering promotion.

## Isolated run

Run `python3 -B -m unittest discover -s dot-experiment/count15` locally. Follow [Jetson preflight](../../AGENTS.md#run-jetson-experiments-safely) with fresh destinations and idle boost. Keep the previous group14, group15, verify13 and reuse13 artifacts in place. Copy instrument.py into runtime dot-experiment/count15. Copy run and client.py with the current compare.py and [isolate](../../jetson/round12/isolate) into runtime count15. The preflight verifies reuse13/client.py and reuse13/reference.json before stopping chat. From the runtime root launch the [guarded wrapper](run).

```sh
umask 077
nohup bash count15/run fresh-count15 >fresh-count15.log 2>&1 </dev/null &
```

Review both guard CSVs, build and model exits, aggregate counts.json, receipt and overall exit. Verify the original profile, chat, hashes, SSH and lock after restoration. The temporary server log is removed from shared memory when the isolated client exits. Keep raw logs and generated code and binaries on the device. Exit the process to retire the instrumented library.

## Decision · 12 December 2026

[One complete request](../../results/2026-12-12/lab-15/count/counts.json) matched its reference. The four device entry totals matched the table exactly with contiguous sequence numbers. Host planner submissions numbered 192 for pair_routes and 256 for plan14, confirming repeated execution through graph replay. The count diagnostic passed. The two earlier profiler traces remain incomplete, and these totals do not replace any historical events.
