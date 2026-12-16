# Round 86 · GPU activity during generation

Replay [Round 73](../stock73/PLAN.md) with the same prompts, order, budgets, checks, guard and restore trap. The sole addition to both engines is sampling. [AastaLLL](https://forums.developer.nvidia.com/t/392127/7) suggested checking GPU load. This is our own diagnostic replay.

**Hypothesis.** GA1A 1.4 (boost72) generates more tokens per estimated GPU-active second than stock llama.cpp on every paired long-code block. Compare pooled tokens divided by summed generation time and by summed estimated active time. Estimate each request's active time as generation seconds times mean [GR3D_FREQ activity](https://docs.nvidia.com/jetson/archives/r36.5/DeveloperGuide/AT/JetsonLinuxDevelopmentTools/TegrastatsUtility.html) as a fraction. This measures device activity, not occupancy or useful instructions.

Sample unprivileged tegrastats every 250 ms alongside GPU devfreq. Use consecutive sample intervals wholly inside streamed generation, from the first visible text to completion for long code. Exclude model load, prompt work and partial intervals. Require at least 20 complete intervals per long request, no gaps above 500 ms, and a higher rate per estimated active second in all three blocks to support the hypothesis. Report clocks and instantaneous VDD_IN sample means. Treat absent EMC counters as unavailable. Keep edits and Short thinking separate. Check answers against each engine's prior hashes. Never execute outputs.

Run only on idle boost72. Keep stock/GA1A, GA1A/stock, stock/GA1A order. Stop only the trial's sampler, restore the original service on exit and verify the profile, libraries, lock and health. No promotion or configuration change.
