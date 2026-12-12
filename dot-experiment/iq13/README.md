# Eight-KiB IQ1_M selectors for fused gate and up projection

The [five-position trace](../../results/2026-12-12/lab-12/five12/operators.tsv) recorded 272 generic MoE launches totaling 193.25 ms, or 7.35% of summed GPU kernel durations. The captured operator was the IQ1_M fused two-row kernel with eight routes and five positions. This corresponds to eight IQ1_M gate/up pairs in the [inventory](../../portability/baseline.json). The [earlier expanded table](../README.md) grew to 32 KiB and showed no overall gain.

**Hypothesis.** Reorder the eight ternary codes per grid entry into one 32-bit permutation selector. This keeps the new table at 2,048 words or 8 KiB. Two byte permutations choose signed integer coefficients from two constant registers. For a digit x in 0–2 and shift bit b, eight times the original coefficient is 8x − 7 − 2b. The two byte banks therefore hold (−7, 1, 9) and (−9, −1, 7). The shift sets bit 2 in each nibble. The [builder](build.py) checks every code and shift and retains the pinned scale decoding. The integer sum with both subscales is bounded in magnitude by 32 × 9 × 128 × 15 = 552,960. Restore scale with a factor of 1/8. Check device results bitwise before drawing any performance conclusion.

Compare the [five12](../five12/README.md) generic fused IQ1_M path (mode 0) with [six adjacent-row layouts](iq1.cuh). Each warp processes two consecutive rows for one token and expert. Keep the same activation inputs, accumulation order, warp reductions and SwiGLU operation.

| Mode | Warps | Dot steps unrolled | Dot implementation |
| --- | ---: | ---: | --- |
| 1 | 4 | 2 | Original arithmetic, grouped rows only |
| 2 | 4 | 1 | Device selector table |
| 3 | 4 | 2 | Device selector table |
| 4 | 4 | 2 | Block-local selector table |
| 5 | 8 | 1 | Block-local selector table |
| 6 | 8 | 2 | Block-local selector table |

**Decision.** Test five and four positions independently. The [probe](probe.inc) checks all 4,096 grid/shift combinations at each offset on synthetic blocks, including signed activation extremes. Require 131,072 finite bitwise dot matches and 516,096 matching fused outputs across discovery and replay. Test dense distinct IDs and padded, repeated and skipped IDs. Set seed 131729 plus position count, adding 37 on replay. Use CUDA events over eight launches per sample, reporting integer nanoseconds per launch. After seven warmup rotations and fourteen measured rotations, replay only the lowest-median candidate against the original with new weights, activations and ID order. Run two warmup pairs and twenty measured alternating pairs. Require at least **15% lower median** on both passes per shape. A 15% kernel reduction would save about 1.1% of summed kernel time if the trace were representative. Test generation, edits, dispatch and quality independently before considering deployment.

## Reproduction

Run `python3 -B -m unittest discover -s dot-experiment/iq13` locally. Follow [preflight, isolation and recovery](../../AGENTS.md#run-jetson-experiments-safely). Copy build.py, iq1.cuh, probe.inc and score.py under a fresh directory in the Jetson runtime's dot-experiment beside fused13/build.py, five12/five and round7/bench. The builder checks the pinned revision and input hashes. From the runtime root with idle boost run the [guarded wrapper](../../jetson/round12/probes) with fresh destinations.

```sh
umask 077
nohup bash round12/probes fresh-iq13 iq13 >fresh-iq13.log 2>&1 </dev/null &
```

Check build and probe exits, the [score](score.py), guard telemetry and restored SSH/chat health. Stop the isolated process to roll back. No weights, serving libraries or power settings change.

## Guarded candidate

The [probe](../../results/2026-12-12/lab-13/iq13/probe.txt) selected mode 4 for both shapes. Replay median kernel time fell from 721.664 to 504.648 µs at five positions (30.07%) and from 525.036 to 405.016 µs at four (22.86%). At the original 7.35% share, the five-position change would save about 2.2% of summed kernel time. Measure request throughput separately.

Use [link.py](link.py) only inside an isolated guarded trial. Pass `dot-experiment/iq13/probe.txt` from the runtime root. It checks the guarded exits, replay, benchmark sources, pinned [fused](../../results/2026-12-12/lab-13/dispatch/fused.sha256) and [combined](../../results/2026-12-12/lab-13/dispatch/combined.sha256) inputs and their original command files. Requalify if those change. It compiles only mmvq.cu and retains the combined verification object. The fast branch requires IQ1_M SwiGLU with separate gate, eight routes, 512 rows, 2,048 input columns, one activation channel and a qualified position count. Shared experts, biases, scales and other cases keep the existing paths. Verify the new `iq13/full/qualification.txt` with `sha256sum -c qualification.txt` in that directory and confirm dispatch in an isolated trace. Roll back by removing the isolated library path from the trial.
