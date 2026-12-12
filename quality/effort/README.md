# Native effort on the Orin NX · 12 December 2026

**Low helped on three simple line edits and lost a solution on three multiple-choice repairs.** Keep the existing settings. Project Chat offers [Low as a manual trial](../../chat/README.md#thinking). Short controls the token cap. Low changes a template setting with the same cap as Full. Neither guarantees a short answer.

The [probe](../../results/2026-12-12/lab-09/probe.jsonl) compared token IDs after rendering a synthetic question and parsing special tokens. Enabled thinking and explicit High matched exactly. Low differed despite identical length. Off differed from both. The server reported a default presence penalty of 1.5. Each live phase reconfirmed these checks.

## Results

Each row compares matched requests in alternating order. The 32K boost server used greedy seed 1, cache disabled, total cap 3,072 and reasoning cap 1,536 when enabled. Wall time includes rejected answers. Generated counts include reasoning. The rate divides those counts by summed generation time.

| Workload and comparison | Matches | Invalid | Generated | Total seconds | Pooled tokens/s |
| --- | ---: | ---: | ---: | ---: | ---: |
| Patch IDs, Off → grammar | 1 → 1 of 3 | 0 → 0 | 9 → 9 | 4.66 → 4.19 | 20.41 → 21.02 |
| Patch IDs, Full → zero penalty | 3 → 3 of 3 | 0 → 0 | 961 → 900 | 31.80 → 29.32 | 34.23 → 35.17 |
| Patch IDs, High → Low | 3 → 2 of 3 | 0 → 1 | 961 → 916 | 31.59 → 33.93 | 34.49 → 30.33 |
| Line edits, Full → zero penalty | 3 → 3 of 3 | 0 → 0 | 351 → 388 | 16.59 → 17.63 | 26.00 → 26.66 |
| Line edits, High → Low | 3 → 3 of 3 | 0 → 0 | 351 → 112 | 16.34 → 6.63 | 26.46 → 31.47 |

- On [patch choices](../../results/2026-12-12/lab-09/effort.jsonl), Low reduced the median from 9.31 to 5.48 seconds but increased the worst wait from 19.26 to 25.89. Its JavaScript reply failed the format check, leaving three gaps unscored. [Zero penalty](../../results/2026-12-12/lab-09/penalty.jsonl) benefited Python while C++ and JavaScript slowed down.
- [Off](../../results/2026-12-12/lab-09/off.jsonl) chose BAC on every task in both conditions, missing six of nine gaps. The [Full grammar comparison](../../results/2026-12-12/lab-09/format.jsonl) stopped at its first pair as planned. Full solved Python in 9.30 seconds. The constrained request generated three tokens in 1.47 seconds with a reasoning signal and no final text. All three gaps were unscored. The pinned sampler applies non-lazy grammars while reasoning. Avoid this grammar for thinking.
- The [development edits](../edits/README.md) each changed one line. [Low](../../results/2026-12-12/lab-09/dev_effort.jsonl) shortened all three waits. [Zero penalty](../../results/2026-12-12/lab-09/dev_penalty.jsonl) shortened only one. All variants matched all three reviewed replacements and inherited six passing examples. No answers required review. The highest word frequency was two and the loop check never triggered. No generated code ran.
- All 32 requests stopped normally and signaled thinking as expected. The route log counted 20 coding and 12 edit requests. Peak 48.78 °C, minimum 2,047 MiB available. This screen reused six easy questions. Neither candidate met both [patch](PLAN.md) and [line edit](EDITS.md) criteria. Preserve the 18 held-out tasks for a revised comparison.

## Reproduction

From the Mac root, verify both plans and reproduce the [summary](../../results/2026-12-12/lab-09/summary.jsonl) with Python 3.10 or newer.

```sh
shasum -a 256 -c quality/effort/frozen.sha256 quality/effort/edits.sha256
python3 -B -m quality.effort.summarize results/2026-12-12/lab-09
```

Follow [preflight](../../AGENTS.md#run-jetson-experiments-safely). Use a fresh private directory under the Jetson runtime for each run. For the live phases, copy [live](live) and [trial.py](trial.py) into it. For the edits, also copy [edit_live](edit_live) there and both the effort and edits Python directories beneath it, including the edits manifest. Only the client grades answers. Keep the references out of the request.

Set `out` to the new directory and `phase` to `probe`, then `off`, `penalty`, `effort` and `format`, one at a time. Inspect the dispatch log, exit code, hashes, maps, signals, route counts, answers and guard samples after each phase. The guard covers the benchmark client on the live server. Handle an early grammar failure separately. For development edits use `edit_live` with `dev_penalty` or `dev_effort`.

```sh
umask 077
set -C
nohup bash "$out/live" "$phase" >"$out/$phase.log" 2>&1 </dev/null &
```

For a standalone template probe with idle chat already stopped, copy [isolated](isolated) next to trial.py in a fresh directory. Run `nohup python3 -B tune/monitor.py "$out/probe.csv" bash "$out/isolated" >"$out/probe.log" 2>&1 </dev/null &` instead of the live probe. Restore the original profile and server afterwards. Keep raw dispatch and server logs on the device.
