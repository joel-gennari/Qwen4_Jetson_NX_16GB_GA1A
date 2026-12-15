# Round 73 · Stock Qwen4 vs GA1A 1.4

[Protocol](PLAN.md) · [Scores](../../results/2026-12-16/lab-73/summary.json) · [Thermal and memory checks](../../results/2026-12-16/lab-73/guards.json)

**16 December 2026.** On the same six long coding requests, GA1A generated tokens **3.34×** as fast as stock and used **68.1% less request time**. All three paired blocks favoured GA1A. These are six different development tasks, one attempt per engine. The result measures the full runtime change, including drafting, routing, template, batching, sampler and CUDA code.

| Workload | Runtime | Tokens | Generation s | Generation tokens/s | Request s | Tokens/s including request time |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Long code | Stock | 5,538 | 352.34 | 15.72 | 359.04 | 15.42 |
| Long code | GA1A 1.4 | 5,647 | 107.42 | 52.57 | 114.59 | 49.28 |
| Edits | Stock | 560 | 35.02 | 15.99 | 40.66 | 13.77 |
| Edits | GA1A 1.4 | 560 | 9.52 | 58.80 | 13.76 | 40.70 |
| Short thinking | Stock | 2,866 | 181.71 | 15.77 | 187.60 | 15.28 |
| Short thinking | GA1A 1.4 | 2,597 | 52.04 | 49.90 | 57.73 | 44.98 |

Rates use total generated tokens divided by the corresponding summed time. Request time includes reading prompts and streaming the answer over loopback. Loading the model, human decisions and offline grading are excluded. Different outputs can take different amounts of time even at the same generation speed.

| Long coding pair | Stock tokens/s | GA1A tokens/s | Ratio |
| --- | ---: | ---: | ---: |
| 1 | 15.72 | 53.87 | 3.43× |
| 2 | 15.71 | 52.98 | 3.37× |
| 3 | 15.72 | 51.09 | 3.25× |

## What passed

- **Long code.** Neither engine hit an output limit. Answer hashes differed on 6/6 tasks. All 12 responses passed the Python syntax check. Functional correctness was untested. No generated code ran. The [32 identical answers](../speed71/README.md) refer to the comparison between two tuned builds.
- **Edits.** Both produced identical text and matched all three expected Python syntax trees. The three edits shared the first block. Treat their rates as descriptive.
- **Short thinking.** The six [Round 35](../../quality/stock35/README.md) trace, scheduling and data questions reuse the exact JSON array checks. Stock passed 3/6 (`ledger`, `schedule`, `rollover`). GA1A passed 3/6 (`ledger`, `loops`, `rollover`). Each request showed the reasoning signal. Generation counts include thinking. No reasoning text was retained.
- **Device.** All six sessions exited cleanly. Peak sampled temperature was 47.593 °C with at least 2,131 MiB available. The same boost72 profile returned to service.

## What stock means

The [original stock runtime](../../results/2026-12-13/lab-35/stock.sha256) is the unmodified [pinned llama.cpp revision](../../snapshots/2026-12-12-boost/upstream) without drafting, with a physical batch of 128. GA1A 1.4 uses [boost72](../boost72.sha256), Q8 DFlash2 depth four, lookup for edits and physical batch 1,024. Both ran on one Orin NX 16 GB at MAXN, using the same Qwen4-35B-A3B IQ1_M and mapped IQ4_NL table. The original installation used 4K. This comparison uses a 32K slot on both sides. Greedy seed 1, penalty 1.5 and no prompt cache reuse. No planner, clarification, tool or review calls.

The [bundle](bundle.py) pairs the six long requests and three edits from Round 72 with the six non-function requests from Round 35. Each block uses a freshly loaded server per engine in stock/GA1A, GA1A/stock, stock/GA1A order. In the records `boost` denotes boost72. The task called `stock` is an inventory problem. Compare the `engine` field to identify the runtime.

## Reproduce

From the repository root, recompute the report from the recorded counters and hashes.

```sh
python3 -B -m unittest discover -s jetson/stock73
python3 -B -m jetson.stock73.report results/2026-12-16/lab-73 | diff - results/2026-12-16/lab-73/summary.json
```

For a device replay, follow the [idle checks and guard procedure](../../AGENTS.md#run-jetson-experiments-safely). Verify the weight hashes and remembered boost72 profile. Use `python3 -B -m jetson.stock73.bundle NEW_DIR` and transfer the directory under the runtime root without renaming it. From that root run `nohup bash NEW_DIR/run >NEW_DIR/dispatch.log 2>&1 </dev/null &`. The bundle reuses the [Round 35 isolation script](../../quality/stock35/run) and [session checks](../../quality/stock35/session) with the new library path, schedule and measurement client. Inspect all dispatch and exit records, library mappings, temperatures, memory and restored chat health. Copy only the six sets of numbered JSONL, CSV, loaded and exit files plus the overall exit and profile.before to a private workstation directory. Run `python3 -B -m jetson.stock73.collect PRIVATE_DIR NEW_RESULT_DIR`. Keep raw logs private.
