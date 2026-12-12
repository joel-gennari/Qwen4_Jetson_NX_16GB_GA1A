# Measuring budgeted CPU sampling

The [pinned sampling loop](https://github.com/ggml-org/llama.cpp/blob/1f48d0c2dfbd2677bfd728649b71ef49e93afa80/common/sampling.cpp#L575-L650) builds candidates after synchronization. Our [compact sampler](build.py) skips every request with a budget object, including when the [budget](https://github.com/ggml-org/llama.cpp/blob/1f48d0c2dfbd2677bfd728649b71ef49e93afa80/common/reasoning-budget.h) has finished. The separate `sampler-profile` build counts those events without changing eligibility.

**Hypothesis.** A large fraction of Full sampling calls spend measurable CPU time building and processing full candidates while counting down the budget or after completion. Compare Off and Full on the same [development prompts](../../quality/effort/PLAN.md), boost 32K, depth three, greedy seed 1, cache disabled, 3,072 total and 1,536 reasoning tokens for Full. Use one process per arm.

**Decision.** Consider a separate fast path experiment only if counting and done together account for a majority of Full calls and their combined CPU time exceeds 5% of Full generation time in each of three alternating pairs. That ratio measures exposure. Only a fraction could be saved. A faster implementation still needs the [parity checks](../../ROADMAP.md#larger-engineering-bets) and independent performance qualification. This experiment cannot promote a serving change.

## Procedure

Check locally with `python3 -B -m unittest discover -s jetson/tune -p 'test_*.py'`. A synthetic C++ fixture exercises all five states, compact and failed collection, backend, unsupported settings and grammar retry. No model is involved.

Follow [preflight and recovery](../../AGENTS.md#run-jetson-experiments-safely). Require the existing idle boost installation, save its state and stop only idle chat. Use the [matching private build](../../CODING_RUNBOOK.md#tuned-automatic-profile) and copy these tune sources alongside the existing ones. Put the reviewed development client at `quality/effort/trial.py` under the runtime root. Reserve fresh names for every build, trial and log. From the Jetson runtime root, start one step at a time.

```sh
umask 077
set -C
export PATH="${QWEN4_VENV:-$HOME/qwen4/.venv}/bin:/usr/local/cuda/bin:$PATH"
nohup python3 -B tune/monitor.py probe_build.csv nice -n 16 python3 -B tune/build.py sampler-profile probe_one >probe_build.log 2>&1 </dev/null &
# Verify successful build, printed digest, telemetry and source diff against tune/compact.
nohup python3 -B tune/monitor.py off1.csv bash tune/sampler_trial off1 probe_one off >off1.log 2>&1 </dev/null &
# Check the exit file, loaded libraries, trial records and guard before each launch.
nohup python3 -B tune/monitor.py full1.csv bash tune/sampler_trial full1 probe_one full >full1.log 2>&1 </dev/null &
```

Then reverse the order in pair two and return to Off first in pair three. Verify routes and the three requests in each arm against uninstrumented controls, including reasoning signal, generated counts, cutoffs, format, answers and timing. Record peak temperature, minimum available memory, total wall time and pooled tokens per generation second. Stop on unexpected results. The trial terminates its own isolated server. Restore the previous serving state, verify SSH, library hashes and chat health if previously running. No launcher or installed library replacement is needed.

## Reading the output

The [probe](sampler_profile.hpp) emits aggregate rows on orderly process exit. Require a zero `exit`, complete telemetry and nonempty `sampler.txt`. For each path divide calls by all calls, and CPU nanoseconds by calls to get its mean cost. For the exposure ratio divide counting plus done CPU nanoseconds by the sum of `generation_ms` from `requests.jsonl` multiplied by one million.

- Compact and collect_failed are actual collection outcomes. Backend covers precomputed probabilities or logits. Grammar and unsupported parameters take priority over budget classification.
- Idle, counting, waiting_utf8, forcing and done identify the [budget state](https://github.com/ggml-org/llama.cpp/blob/1f48d0c2dfbd2677bfd728649b71ef49e93afa80/common/reasoning-budget.cpp) on otherwise parameter-eligible full calls. Candidate collection might still fail if attempted.
- The thread CPU clock covers candidate preparation through token selection, including grammar retries and instrumentation overhead. It excludes initial GPU synchronization, later token acceptance and sampler cloning. Process totals can include speculative work later rolled back and any other sampling through the same function. Counts may differ from output tokens.

Keep server logs, command records and binaries local. Counters carry no prompt text, token IDs or reasoning.

## First pair · 12 December 2026

The [isolated Off run](../../results/2026-12-12/lab-09/sampler/off1/sampler.txt) recorded nine compact calls, totaling 1.44 ms of CPU time. [Full](../../results/2026-12-12/lab-09/sampler/full1/sampler.txt) recorded 952 counting calls and nine done calls, totaling 555.17 ms. Neither reported timer errors. Counts, final patch IDs, routes, finish reasons and reasoning signals agreed with the uninstrumented development controls. The [Full requests](../../results/2026-12-12/lab-09/sampler/full1/requests.jsonl) produced 961 tokens in 28.215 seconds of generation and 32.407 seconds wall time. Off produced nine tokens in 0.444 seconds of generation and 4.611 seconds wall time. These tiny final answers make Off throughput a poor reference for coding speed.

The measured CPU time was **1.97% of Full generation time**. The first pair failed the 5% condition, so no further pairs or fast path changes followed. This is a single exposure measurement with no speedup claim. Peak 48.50 °C and minimum 2,242 MiB available across both guarded trials. Natural stops did not exercise forced endings or partial UTF-8.
