# Large Q4_K projection follow-up

The [round 12 sweep](../verify12/README.md) missed its three-shape threshold. At 248,320 rows the 1,184-byte pitch and three-block launch bound saved 4.63%. The 1,168-byte pitch saved only 0.61%. Test whether the former advantage repeats at four and five columns with new inputs. Leave smaller projections untouched.

Compare T5 mode 4 with [stripe2048](../verify12/stripe.cuh) at seed 121313. Require 2,234,880 finite bitwise matches across the two column counts and ≥2% lower median CUDA time on **each**. Four warmup pairs precede 20 alternating pairs per shape, two launches per sample. This screen qualifies only a later isolated inference trial. Exiting the standalone process rolls back the test.

Run `python3 -B -m unittest discover -s dot-experiment/verify13` locally. Keep the pinned T5 and verify12 build inputs including verify12/bench on the Jetson. Copy build.py, large.inc and score.py to a fresh dot-experiment directory. Follow [preflight and restoration](../../AGENTS.md#run-jetson-experiments-safely). From the runtime root, use the [guarded wrapper](../../jetson/round12/probes) with new destinations, for example `nohup bash round12/probes fresh-large verify13 >fresh-large.log 2>&1 </dev/null &`. Review stage exits, telemetry, parity, score and restored chat health.

## Device decision · 12 December 2026

[Both comparisons](../../results/2026-12-12/lab-13/verify13/probe.txt) passed parity. Four columns improved from 3,862.696 to 3,686.464 µs (4.56%). Five improved from 3,882.280 to 3,693.744 µs (4.86%). These are kernel times only.

The [isolated linker](link.py) requires the separately qualified [fused13](../fused13/README.md) build. It verifies its source and object receipt, keeps its mmvq object and replaces only the 248,320-row Q4_K dispatch at four and five columns. Keep other shapes on T5. After successful guarded probes and a verified fused13 link, copy link.py beside the original probe files. Use the same preflight, isolation, CUDA environment and guard as above. From the runtime root under the experiment lock with idle chat paused, run this additional stage.

```sh
d=dot-experiment/verify13
nohup python3 -B tune/monitor.py "$d/link.csv" nice -n 18 python3 -B "$d/link.py" "$d/probe.txt" >"$d/link.log" 2>&1 </dev/null &
# After successful exit and guard review
(cd "$d/combined" && sha256sum -c qualification.txt)
```

Confirm dispatch, paired inference, quality, edits and memory independently. End the isolated process and restore the original profile and service.
