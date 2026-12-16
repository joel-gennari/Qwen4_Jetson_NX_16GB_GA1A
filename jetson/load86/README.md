# Round 86 · GPU activity on stock Qwen4 and GA1A 1.4

16 December 2026 · [Protocol](PLAN.md) · [Timings](../../results/2026-12-16/lab-86/summary.json) · [GPU results](../../results/2026-12-16/lab-86/gpu.json) · [Guard checks](../../results/2026-12-16/lab-86/guards.json)

**Generation rose from 15.71 to 52.63 tokens/s (3.35×) while GPU activity rose by 1.56 percentage points.** Both engines kept the GPU busy. Every included clock sample read 918 MHz. [AastaLLL](https://forums.developer.nvidia.com/t/392127/7) suggested checking GPU load. We ran the comparison on our original Jetson. This is a repeat measurement by the project.

| Six long Python requests | Stock llama.cpp | GA1A boost72 |
| --- | ---: | ---: |
| Generated tokens | 5,538 | 5,647 |
| Generation seconds | 352.45 | 107.30 |
| Generation tokens/s | 15.71 | 52.63 |
| Total request seconds | 359.07 | 114.44 |
| Tokens/s including request overhead | 15.42 | 49.35 |
| Complete GPU sample intervals | 1,374 | 413 |
| GPU active time as a share of generation | 93.71% | 95.27% |
| Tokens per estimated GPU-active second | 16.77 | 55.24 |
| Mean input power during generation (VDD_IN) | 17.34 W | 20.21 W |
| Estimated input energy per output token | 1.103 J | 0.384 J |

The rate per estimated GPU-active second rose **3.29×**. The increased share of active time alone cannot explain the gain. DFlash2 proposes four tokens for Qwen4 to verify together. The six replies delivered 5,647 tokens over 1,464 passes, or 3.86 per pass including initial tokens. See the [pass accounting](../../BARE_METAL.md#one-pass-through-the-model). This comparison changes the entire runtime, including the CUDA kernels, sampler, template and batching. It cannot attribute the gain to any single change. Activity alone cannot distinguish arithmetic from memory stalls. The unprivileged samples lacked EMC counters.

| Paired block | Stock tokens/s | GA1A tokens/s | Stock activity | GA1A activity | Ratio per estimated active second |
| --- | ---: | ---: | ---: | ---: | ---: |
| Stock first | 15.71 | 53.98 | 94.23% | 95.25% | 3.40× |
| GA1A first | 15.71 | 53.08 | 94.68% | 95.54% | 3.35× |
| Stock first | 15.72 | 51.08 | 92.49% | 95.04% | 3.16× |

## What we measured

- Same Orin NX 16 GB, MAXN, Qwen4-35B-A3B IQ1_M, mapped IQ4_NL table, 32K context, greedy seed 1 and penalty 1.5. No prompt reuse or thinking for long code. Each block contained two distinct prompts run once per engine. The six sessions used the [Round 73 schedule and binaries](../stock73/README.md#what-stock-means). The loaded file lists matched that run. The [Round 84 experimental kernel](../speed84/PLAN.md) was absent.
- The client timestamped unprivileged `tegrastats --interval 250` lines with a monotonic clock and read GPU devfreq alongside them. [GR3D_FREQ](https://docs.nvidia.com/jetson/archives/r36.5/DeveloperGuide/AT/JetsonLinuxDevelopmentTools/TegrastatsUtility.html) reports the fraction of time the device was active. For each long reply we retained intervals whose two endpoints fell between first visible text and stream completion. The shortest reply had 56 intervals. The longest observed interval was under 257 ms. The [per-request sums](../../results/2026-12-16/lab-86/activity.json) exclude the raw traces.
- Divide sums by interval count for each request and weight those means by server generation seconds. Estimate active seconds from activity and input joules from the first, instantaneous VDD_IN reading. Divide total tokens by pooled seconds and pooled joules by total tokens. **Estimated energy per token fell 65.2%** despite higher mean power. This covers the input rail during generation only. It includes other components, has no idle subtraction and excludes loading and prompt processing.
- Each engine reproduced its own 15 previous answer hashes. Long replies differed across engines on all six prompts. All parsed without truncation. We did not run generated code or test functional correctness. Both passed the three identical edits (15.99 vs 58.73 tokens/s) and scored 3/6 on Short reasoning with different misses. Neither group contributes to the GPU comparison.
- All six exits were clean. Peak sampled temperature was 49.218 °C and minimum available memory was 2,037 MiB. Keep boost72. A future attribution test would vary one optimisation at a time under the same sampling conditions.

## Recheck the results

From the repository root run the following commands.

```sh
python3 -B -m unittest discover -s jetson/load86
python3 -B -m unittest discover -s jetson/stock73
r=results/2026-12-16/lab-86
python3 -B -m jetson.stock73.report "$r" | diff - "$r/summary.json"
python3 -B -m jetson.load86.report "$r" | diff - "$r/gpu.json"
```

For another device replay, first follow the [gateway and device checks](../../AGENTS.md#run-jetson-experiments-safely) and the [Round 73 procedure](../stock73/README.md#reproduce). Substitute `python3 -B -m jetson.load86.bundle NEW_DIR` for the builder. Use fresh private directories. Include each session's .samples and .windows files with the private receipts. Run `python3 -B -m jetson.load86.report PRIVATE_DIR NEW_RESULT_DIR` to reduce them. Keep raw logs and session state outside Git. Restore any previously running idle gateway after the lock is free.
