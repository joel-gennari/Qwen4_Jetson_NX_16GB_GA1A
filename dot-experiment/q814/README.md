# Smaller Q8_0 stages for the 8,192 × 260 HC projections

The [combined dispatch trace](../../results/2026-12-12/lab-13/dispatch/operators.tsv) grouped all few-column launches together. Further grouping on the device identified 2,704 unbatched Q8_0 launches on a 17 × 1 × 1 grid totaling 108.8 ms, about 4.2% of summed GPU time. A 25% reduction here could save roughly 1% of kernel time.

[The candidate](q8.cuh) halves the pinned ring from 69,632 to 34,816 bytes. Test whether allowing two resident blocks per SM helps these 17-block launches. Each warp consumes its original four pairs of 256-value units in order, one unit per stage. Reuse the pinned MMA and preserve cross-warp addition order. Clamp reads on the final four-row tile and bound output stores.

Compare stock against the candidate at four and five columns on 16 distinct synthetic matrices (34.5 MiB). Require 74,880 finite bitwise matches across dense and padded strides, untouched guard cells and the expected residency increase from one block to two. After four warmup pairs, alternate 20 CUDA event pairs per shape, each arm traversing all 16 matrices at the dense stride. Require ≥10% lower median time on both shapes before considering isolated inference testing.

Run local checks with `python3 -B -m unittest discover -s dot-experiment/q814`. Keep next/bench and verify12/build.py available on the pinned Jetson. Copy build.py, q8.cuh, probe.cu and score.py to a fresh dot-experiment/q814. Follow [preflight and recovery](../../AGENTS.md#run-jetson-experiments-safely) and from the runtime root launch `nohup bash round12/probes fresh-q814 q814 >fresh-q814.log 2>&1 </dev/null &` with unused paths. Check exit files, telemetry, score and restored service health. The probe exits without installing a library or changing the server configuration.

## Decision · 12 December 2026

**Reject.** [The device probe](../../results/2026-12-12/lab-14/q814/probe.txt) completed all parity checks and timed pairs. The CUDA occupancy API predicted two and four resident blocks, exceeding the predeclared one and two. The [wrapper](../../results/2026-12-12/lab-14/q814/wrapper.exit) correctly halted on that mismatch. The recorded medians at four columns fell from 48.038 to 44.619 µs (7.12%). At five they fell from 48.032 to 44.596 µs (7.15%). Both also missed 10%. The scorer now prints measurements before enforcing the unchanged residency check. It intentionally returns a failure on this file.
