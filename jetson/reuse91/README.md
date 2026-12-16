# Round 91 · Verifying interrupted replies

**Keep the production router unchanged.** In the better of two isolated comparisons, 186 accepted draft tokens accounted for 24.7% of 754 generated tokens. The time saved across eight revised answers was 239 ms (1.3%). SQL alone cost 293 ms extra. The largest wins came from repeated code and data. These small, mixed results on reused tasks do not qualify a general default.

## Experiment

[Round 90](../partial90/README.md) showed that an unverified assistant prefix can lock in a mistake. Here the previous output is available only to the speculative drafter. The model still receives the entire revised request and verifies proposed tokens in context. The [isolated router](verified.py) extends [r88](../prefix88/README.md) with a temporary per-slot hint for greedy, single-response live requests. It accepts 64–4,096 bytes of plain text, tokenized without special tokens. All evidence is from synthetic requests. The installed gateway and runtime have no such interface.

The hypothesis was that verifying longer runs of old tokens would preserve the revised answer and beat fresh generation including cancellation. The [client](bench.py) repeats the same eight interrupted [cases and checks](../partial90/trial.py) with AB, BA order alternating by task. A and B use the same candidate binary. Only B supplies the immediately preceding partial output. Each arm generates its own draft from scratch, closes the stream at the visible threshold, waits for the idle slot and sends the revision with normal prompt caching. All 32 interruptions occurred before completion. The preceding draft hashes match within every pair.

- **[Any matching span](../../results/2026-12-16/lab-91/verified.jsonl)** uses the last occurrence of eight matching tokens, with at least 12 more available. It presents at most 24 more to the pinned n-gram drafter. In SVG, four 20-token attempts each kept one. Aggregate time rose 10.1%.
- **[Matching start](../../results/2026-12-16/lab-91/prefix.jsonl)** requires an exact match from the start through at least 16 generated tokens. A divergence from that prefix disables further reuse. It tests the same cases after inspecting the first result. Neither comparison is independent validation.

| Revision | Any span, accepted / offered | Matching start, accepted / offered | Fresh ms in second run | Matching start ms |
| --- | ---: | ---: | ---: | ---: |
| HTML | 60 / 65 | 48 / 48 | 1,995 | 1,866 |
| JSON | 8 / 64 | 0 / 0 | 2,456 | 2,495 |
| Python | 48 / 48 | 48 / 48 | 2,188 | 2,032 |
| CSV | 45 / 45 | 24 / 24 | 2,074 | 1,925 |
| SVG | 48 / 124 | 43 / 43 | 3,359 | 3,185 |
| INI | 20 / 20 | 0 / 0 | 1,750 | 1,763 |
| SQL | 24 / 24 | 23 / 30 | 2,416 | 2,710 |
| Prose | 0 / 0 | 0 / 0 | 1,800 | 1,825 |
| **Total** | **253 / 390** | **186 / 193** | **18,039** | **17,800** |

Counters cover long proposals (more than four tokens) during hinted steps, excluding speculative replay and the extra token sampled by the target. They measure acceptance, not avoided compute. All revised answer hashes matched their fresh controls. All arms passed six checks out of eight. JSON and Python failed even with fresh generation. No generated answers were executed. The timer spans cancellation through revised stream completion, excluding the initial draft, human pause, SSH and UI. It does not measure latency after pressing Enter.

| Comparison | Fresh / hinted time | Generation tokens/s, fresh / hinted | Peak °C | Minimum free MiB |
| --- | --- | --- | ---: | ---: |
| Span | 18.404 / 20.270 s | 61.66 / 53.35 | 47.28 | 2,151 |
| Start | 18.039 / 17.800 s | 61.88 / 63.03 | 47.19 | 2,199 |

Generation rates divide all revised tokens by summed server generation seconds on short repetitive tasks. Use the [six-request benchmark](../../results/2026-12-16/lab-86/summary.json) for general throughput.

## Reproduce the analysis

Run from the repository root without the model.

```sh
python3 -B -m unittest discover -s jetson/reuse91
python3 -B -m jetson.reuse91.report
```

For a new device trial follow the [guarded procedure](../../AGENTS.md#run-jetson-experiments-safely). In a fresh private reuse91- directory under the runtime, stage bench.py, verified.py, [trial.py](../prefix87/trial.py), [preview.py](../prefix88/preview.py) and Round 90 trial.py as cases.py. From the runtime root use the guarded runner with bench.py, then a fresh directory with the optional `--prefix-only` flag. Use boost72 32K, one isolated slot on 18094, temperature 0, seed 1, presence penalty 1.5, thinking off and a 320-token cap. Run report.py with `--collect` in the private trial directory to join counters from the server log with the measurements. Keep logs private. Both trials restored boost72 on 8094, the original r88 library and the authenticated gateway. Future qualification needs fresh longer edits, repeated controls, independent checks and latency through the real terminal.
