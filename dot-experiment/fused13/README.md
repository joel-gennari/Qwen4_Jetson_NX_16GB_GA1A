# Adjacent rows in IQ2_XXS fused verification

The [five-position trace](../../results/2026-12-12/lab-12/five12/operators.tsv) attributed 19.00% of summed kernel time to fused2048_five, averaging 466.7 µs per launch across 1,071 calls. If that share were also true of generation time, a 10% kernel reduction would improve throughput by about 1.94%. This estimate excludes changes in draft acceptance, launch overhead and CPU work. Only a model comparison can establish the gain.

**Hypothesis.** Grouping 4, 6 or 8 warps on adjacent row pairs of one token and expert may improve weight locality and amortize selector staging across more rows. Also try four warps with launch bounds requesting 9 or 10 resident blocks and, separately, unroll both dot steps. The [generated kernel](build.py) keeps the existing sign and scale math and warp reductions. All six variants stage the same 384 selectors. For six warps the partial block discards its extra warps after the barrier.

**Decision.** Compare five positions first against [five12](../five12/README.md) and four against [T11](../round11/README.md). Require finite bitwise parity with dense distinct experts, then repeated and negative IDs with padded strides. The [probe](probe.inc) checks 442,368 floats across all candidates then 73,728 for the selected pair of winners. Use 14 measured rotations of seven arms after seven warmup rotations, eight launches per CUDA event sample, reporting integer nanoseconds per launch. Select one candidate per shape by lowest median. Repeat with different synthetic weights, activations and expert order for 20 alternating pairs after two warmup pairs. The [scorer](score.py) verifies selection and requires at least 1% lower median on both passes per shape. End the isolated process to roll back. No model, deployment or library changes.

Run `python3 -B -m unittest discover -s dot-experiment/fused13` locally. Follow [preflight and recovery](../../AGENTS.md#run-jetson-experiments-safely). Copy build.py, probe.inc and score.py to a fresh directory directly under the device runtime's dot-experiment beside five12/five and round7/bench. From the runtime root with idle boost, use the [guarded wrapper](../../jetson/round12/probes) with fresh output paths.

```sh
umask 077
nohup bash round12/probes fresh-fused13 fused13 >fresh-fused13.log 2>&1 </dev/null &
```

Inspect stage exits, timings, guard telemetry and SSH/chat restoration before proceeding. Check numerical parity, actual dispatch, sustained speed and quality in a separate inference comparison before any promotion.

## Optional isolated model build

After the [round 12 wrapper](../../jetson/round12/probes) succeeds, copy [link.py](link.py) beside the probe source. The linker requires both stage exits, an empty probe error log, matching source and five12 build digests, complete parity and a qualifying replay. Only eligible fused shapes change. All down projections, other position counts and unqualified paths retain the five12 implementation. From the idle runtime root under the same isolation and lock, with CUDA on PATH, run the next stages separately.

```sh
d=dot-experiment/fused13
nohup python3 -B tune/monitor.py "$d/link.csv" nice -n 18 python3 -B "$d/link.py" "$d/probe.txt" >"$d/link.log" 2>&1 </dev/null &
# After a successful build, check telemetry and hashes before any inference.
(cd "$d/t13" && sha256sum -c qualification.txt)
```

The receipt covers packed.cuh, mmvq.cu, mmvq.o and candidate.so. Verify clustered2048 dispatch against five12 on an isolated server. Restore the original profile, SSH and chat health after each trial.

## Device results · 12 December 2026

[Both shapes](../../results/2026-12-12/lab-13/fused13/probe.txt) selected mode 6, four warps per block with both dot steps unrolled. It used 72 registers per thread against 61 on the controls, 1,536 shared bytes and zero local bytes. The [probe](../../results/2026-12-12/lab-13/fused13/probe.csv) peaked at 47.625 °C with at least 12,979 MiB available. Both paths qualify for an isolated model comparison.

| Positions | Initial reduction | Control replay µs | Candidate replay µs | Replay reduction |
| ---: | ---: | ---: | ---: | ---: |
| 5 | 4.98% | 468.736 | 445.594 | 4.94% |
| 4 | 2.46% | 367.896 | 358.744 | 2.49% |
