# Down projection warp layout and independent replay

**Hypothesis.** [Eight warps per expert](../../results/2026-12-12/lab-12/down12/probe.txt) saved about 10% at two positions but slowed three and four. Smaller groups or multiple positions within one block might improve locality or occupancy. Prioritize four positions, the usual depth-three verification shape. Keep T7 sign arithmetic, scalar reduction order and half-warp writers throughout.

Compare T7 and the [down12](../down12/README.md) eight-warp kernel against groups of 2–6 warps per expert. For 3, 5 and 6, mask inactive whole warps before any data access in the last block. Also test groups of 2 and 4 warps per expert with all positions in one block. Each warp still handles two rows. No new barriers or selector tables.

**Selection.** Test IQ2_XS and IQ2_S independently at four, three and two positions. Before timing either pass require bitwise agreement and finite results across dense distinct IDs plus padded, repeated and skipped IDs. Eight variants × two layouts × nine total positions × eight routes × 2,048 rows × two types gives 4,718,592 comparisons per pass. For each shape rotate the launch order once for warmup and measure 18 rotations of eight launches using CUDA events. Report nanoseconds per launch. Select the fastest new layout by median on seed 131212. Replay just that choice and both controls on fresh weights, activations and a new permutation of the 32 distinct IDs, seed 131413. The [scorer](score.py) rejects any changed winner selection or incomplete record. Require ≥1% improvement against both controls in both passes per format and position count. Otherwise accept the original eight-warp mode only if it beats T7 by ≥1% twice. Keep T7 on every other shape. No deployment from a kernel timing.

Locally run `python3 -B -m unittest discover -s dot-experiment/down13`. Follow [preflight and recovery](../../AGENTS.md#run-jetson-experiments-safely). Copy build.py, fixture.inc, timing.inc and score.py into a fresh folder under the runtime dot-experiment directory beside down12 and round7. The [builder](build.py) checks the original down12 build.py, down.cuh and probe.inc hashes and pinned T7 inputs. From the runtime root on an idle board with sleeping boost use the guarded [round 12 wrapper](../../jetson/round12/probes) with fresh names.

```sh
umask 077
nohup bash round12/probes fresh-down13 down13 >fresh-down13.log 2>&1 </dev/null &
```

Review each exit, guard sample, score and SSH/chat recovery before any model comparison. The standalone probe loads no model and leaves libraries unchanged. Roll back by ending the isolated run and restoring the saved profile.

## Device decision · 12 December 2026

[Both passes](../../results/2026-12-12/lab-13/down13/probe.txt) matched 4,718,592 values each. Four warps per expert beat the eight-warp control by 3.15% on IQ2_XS and 1.48% on IQ2_S in the two-position replay. No candidate qualified at three or four positions. Keep the current down kernels. Revisit two positions only if they account for meaningful generation time on a supported workload.
