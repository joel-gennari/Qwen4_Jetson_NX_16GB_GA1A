# Pairing five-position IQ2_XXS projections during CUDA graph replay

[The first pairing experiment](../../results/2026-12-12/lab-14/group14/probe.txt) reduced weighted duration by about 20% in mode 3 but slowed distinct routes by 1.59% and 1.64%. Keep the same requirement of zero distinct slowdown. Can we hide the route read behind selector staging, eliminate the planner launch with warp voting, or offset its cost by decoding the same bytes more efficiently?

[The builder](build.py) checks the original [group14](../group14/README.md) sources and uses its fixture, route order, activation scales, padded layouts and pairing policy. Test every candidate against [fused13 mode 6](../fused13/README.md). Each candidate uses four warps and stages selectors before branching on its assignment. The planner modes rebuild all 40 entries inside each graph replay. The [inline modes](inline.cuh) use two warp votes to identify matching slots in 40 bits. They need no scratch or auxiliary launch. Odd occurrences in zero-based order skip their store because the previous occurrence writes both outputs.

| Modes | Lookup | Minimum resident blocks | Pair loop unroll | Decode method |
| --- | --- | ---: | ---: | --- |
| 1 / 6 | Planner / inline | 7 | 1 | Shared selectors |
| 2 / 7 | Planner / inline | 8 | 2 | Shared selectors |
| 3 / 8 | Planner / inline | 8 | 2 | Arithmetic signs |
| 4 | Planner | 7 | 1 | Aligned reads |
| 5 / 9 | Planner / inline | 8 | 2 | Aligned reads |

Arithmetic signs use the [down14 bit spread](../down14/build.py) after completing each seven-bit selector with its parity bit. Aligned reads treat each pair of 66-byte weight blocks as 33 aligned words. Take three consecutive words and shift by 16 or 32 bits to recover two adjacent four-byte fields. These variants require four-byte aligned tensor bases and full block pairs. A future backend must check those conditions for both weight arrays. Any planner variant would also need independent, stable device scratch per overlapping graph execution.

Capture one CUDA graph for each mode and input stride, including the control. Use the same addresses with changing routes. Require 4,423,680 finite bitwise comparisons over the two new seeds. The padded case includes skipped slots. Time dense layouts through CUDA graph replay, discarding ten warm-up rotations and retaining twenty measured rotations per pattern, eight calls per event interval. Reverse rotation order for the second pass. Use the [prior histogram weights and balanced and concentrated layouts](../group14/README.md). Require ≥5% lower weighted duration and ≥5% lower duration for both 24-distinct patterns, with **no slowdown** on all-distinct input. Each candidate must pass independently on both seeds. No extrapolation to model throughput. A passing variant still needs backend qualification, dispatch confirmation, exact response parity, matched generation and quality checks.

## Run and recovery

Run `python3 -B -m unittest discover -s dot-experiment/group15` locally. Follow [Jetson preflight](../../AGENTS.md#run-jetson-experiments-safely) and [isolation](../../ROUND7.md). Copy build.py, inline.cuh and score.py under the runtime's fresh `dot-experiment/group15`. Keep the previous group14 sources, qualified fused13/t13 header and round7/bench compiler command and probe available. From the runtime root with idle boost, use the [guarded wrapper](../../jetson/round12/probes) with fresh output names.

```sh
umask 077
nohup bash round12/probes fresh-group15 group15 >fresh-group15.log 2>&1 </dev/null &
```

The standalone process releases its graphs and device allocations when it exits. Keep all serving libraries unchanged. Verify guard logs, exits, SSH, profile and chat restoration. Collect probe.txt, telemetry and exit codes only. Run `python3 -B dot-experiment/group15/score.py PATH_TO_PROBE_TXT` to check the gates.

## Decision · 12 December 2026

[Both passes](../../results/2026-12-12/lab-15/group15/probe.txt) qualified modes 4, 5 and 9. Mode 5 had the best weighted reductions, 23.56% and 23.59%, saving 5.49% and 5.54% even with fully distinct assignments. Its balanced and concentrated cases at 24 distinct experts saved 32.44% and 16.89% on the first run, 32.42% and 17.40% on replay. The relative frequency of these layouts on actual tasks is unknown.

[The isolated linker](link.py) requires the [qualified down14 build](../../results/2026-12-12/lab-14/dispatch/backend.sha256) and the original probe evidence. It checks operand alignment and shape, uses a temporary per-stream plan like down14 and retains the previous paths for other cases. Follow the [combined comparison](../../jetson/five12/README.md#combined-expert-reuse) to verify dispatch and test paired generation before drawing a performance conclusion. No standalone result changes a default.
