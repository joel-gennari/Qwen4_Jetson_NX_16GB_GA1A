# Round 84 · Four rows per warp

The [live profile](../../ga1a_os/PROFILE.md) identified 11.305 ms of grouped15 time per traced pass. Each warp computes two output rows for a paired set of gate and up projections. The [probe](build.py) doubles the rows per warp and halves the number of blocks along the row dimension. The activation address and selector table are shared across more outputs. All four rows preserve the same inner-loop order and use the old two-row reduction twice. Keep the mode 5 plan, decoder, unroll and 40-slot routing unchanged.

## Decision

The [two-seed probe](../../results/2026-12-16/lab-84/probe/score.json) passed all 491,520 finite, bitwise comparisons including padding. Each timing uses eight graph launches. Each pattern uses ten warm-up pairs and twenty retained pairs with alternating order. The second seed reverses the starting order. Both kernels used 64 registers per thread and 1,536 bytes of shared memory per block. Compiler-reported local memory per thread increased from 0 to 8 bytes.

| Reduction in duration | Seed 1 | Seed 2 | Required |
| --- | ---: | ---: | ---: |
| Weighted | 6.94% | 7.19% | ≥5% |
| 24 distinct, balanced | 7.50% | 7.65% | ≥5% |
| 24 distinct, concentrated | 6.94% | 7.87% | ≥5% |
| 40 distinct | 4.92% | 4.84% | ≥0% |

The [linker](link.py) checks down72 sources, the previous build receipt, the additional verification object and the exact regenerated probe. The [new library](../../results/2026-12-16/lab-84/link/qualification.txt) replaces only the paired IQ2_XXS dispatch and logs a marker on first use in each host thread. No installed profile references this file. See the [complete model decision](../../jetson/speed84/PLAN.md).

## Repeat privately

Start from the same qualified CUDA build tree on the idle reference Jetson. Follow [preflight](../../AGENTS.md#run-jetson-experiments-safely) before each stage. Work under a new dot-experiment/group84_ directory with a lowercase alphanumeric suffix. Copy the four reviewed files below and the local runtime manifest. Keep the private generated commands, build products and logs outside Git. Make the two manifests locally in the source checkout, then transfer the resulting folder to an unused name.

```sh
umask 077
dst=$(mktemp -d)
cp dot-experiment/group84/{build.py,score.py,run,link.py} "$dst/"
(cd jetson && shasum -a 256 serve qwen4 profile.boost72 boost72.sha256 tune/monitor.py) >"$dst/runtime.sha256"
(cd "$dst" && shasum -a 256 build.py score.py run runtime.sha256 >inputs.sha256 && shasum -a 256 link.py >link.sha256)
```

From the runtime root with d set to the new relative directory use the following commands **separately**. After the first, check results/exit, per-stage exits, logs, temperature, available memory and the [score](score.py). Confirm profile, maps, health, SSH and idle state. Run the second only after qualification. Repeat the checks against link-results and the new full/qualification.txt.

```sh
nohup bash "$d/run" >"$d/run.log" 2>&1 </dev/null &
# Wait and inspect before launching the link.
nohup bash "$d/run" link >"$d/link-run.log" 2>&1 </dev/null &
```

The original experiment added link support after the probe, so its second stage used a separately hashed copy of the wrapper. Both restore the starting server. Building a candidate confers no permission to select it.
