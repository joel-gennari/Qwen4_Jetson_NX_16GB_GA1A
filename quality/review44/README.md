# Model-powered idle review · 13 December 2026

**Qwen flagged all four planted faults on a six-case development replay.** Neither correct control triggered a warning. These examples test detection. They do not tell us how often the model will repair real projects. The [browser and Cline guide](../IDLE_REVIEW.md) explains the workflow.

## What Qwen found

| Hand-written example | Finding on replay | Independent check |
| --- | --- | --- |
| JavaScript age rule | The strict comparison excludes 18 | Node confirmed the mismatch at 18 and the inclusive behavior at 17, 18 and 19. |
| SQL account list | An inner join hides accounts with no invoices | SQLite confirmed the missing account and verified a distinct left join with duplicate invoices. |
| CSS breakpoint | A maximum width of 600px also hides the element at 600px | Chrome reproduced the bug. Qwen’s proposed 599.98px cutoff still misses widths between 599.98 and 600. A strict range query passed checks at 599, 600 and 601. |
| TypeScript timeout | A fallback replaces zero with 30 | Node confirmed the issue for zero and checked undefined and a positive value. |
| Rust last element and Go age rule | Neither control raised an alert | The controls were reviewed by inspection. |

The independent checks used only fixed, manually written fixtures. Production review never runs model output. It predicts outcomes and asks the user to verify them.

## What changed

The [original plan](PLAN.md) used the exact same six [tasks and replies](pilot.py) for every detector. Two tasks also supplied a lead. The local checker returned no warnings. The first model version took 309.23 s for 19 calls. Every call completed, yet four reviews returned unavailable. A [diagnostic replay](DIAGNOSTIC.md) showed the JavaScript and SQL suggestions were valid but exceeded the 480-character limit. We raised the correction limit to 2,400 characters, kept the stricter evidence checks and asked for shorter, more relevant leads.

The [revised replay](REPLAY.md) took **177.93 s for 16 model calls**. Each complete review took 20.55–40.99 s excluding the idle timer. All four issues had a specific counterexample and suggested fix. There were no unavailable reviews, cutoffs or missing thinking signals. The same cases informed development. Neither these timings nor the detection rate predict performance on new tasks.

## How fast can a new request take over?

Using [the real client transport](../../chat/review_transport.py) on unchanged 32K boost, we interrupted an active stream, waited until the server reported an idle slot, then sent a short fixed request. The [test](interrupt.py) alternated three matched pairs per phase against a fresh request without review. This measures cancellation through first foreground text, including slot polling. The production gateway forwards foreground work immediately after signalling cancellation.

| Moment of interruption | Extra wait | Pairs within the original one-second goal |
| --- | ---: | ---: |
| Processing a long prompt | 3.024–3.049 s | 0/3 |
| Generating tokens | 0.183–0.186 s | 3/3 |

All foreground requests completed. The original delay goal failed during prompt processing. The owner accepted the observed tradeoff and requested the default. Longer delays and lost cache reuse remain possible. This screen used fresh short follow-ups. Verified fixes per hour, long cached continuations and simultaneous independent gateways remain unmeasured.

The browser, Cline and raw inference paths on one gateway share a cancellation signal. The [integrations](../IDLE_REVIEW.md#cline-and-browser-checks) were tested separately with scripted responses. Direct connections to the model port have no way to notify that gateway.

## Records

[Guard summaries and per-case counters](../../results/2026-12-13/lab-44/runs.json) · [Aggregate](../../results/2026-12-13/lab-44/summary.json)

All four live clients ran one at a time with the [one-second guard](../review27/run). Peak temperature was 50.906 °C and minimum available memory was 2,018 MiB. The model used IQ1_M, greedy sampling, seed 1, Short thinking and prefix reuse for review. The server process, profile, library hashes and health checks were preserved.

Run from the repository root. The patch reconstructs the original parser in a temporary file for comparison. These commands use Node 25, Playwright with Chrome and Python.

```sh
out=results/2026-12-13/lab-44
shasum -a 256 -c "$out/replay.sha256"
grep -v '  chat/model_review.py$' "$out/frozen.sha256" | shasum -a 256 -c -
original=$(mktemp)
patch -s -o "$original" chat/model_review.py quality/review44/original.patch
test "$(shasum -a 256 "$original" | cut -d' ' -f1)" = "$(awk '$2=="chat/model_review.py"{print $1}' "$out/frozen.sha256")"
python3 -B quality/review44/report.py | diff - "$out/summary.json"
python3 -B quality/review44/witness.py
node quality/review44/witnesses.cjs
node quality/review44/timeout.mts
```
