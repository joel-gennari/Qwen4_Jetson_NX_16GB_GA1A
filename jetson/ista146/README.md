# Round 146 · Can mixed precision recover 19/20 at 64K?

**Both mixed precision and full FP16 fit at 64K batch 384 after changing expert placement. Neither reached 19/20.** The three 64K configurations each solved 18 short tasks and all three two-file projects. Q8 was fastest. Keep the installed 64K Q8 batch 256 service and the original 32K FP16 fallback.

## Coding results

The [32K mixed runs](../../results/2026-12-20/lab-146/mixed.json) and [64K capacity runs](../../results/2026-12-20/lab-146/capacity.json) used the same 16 GB Orin NX in MAXN. Controls come from [Round 144](../ista144/README.md) and [Round 145](../ista145/README.md). K includes the index keys. The cache column includes both allocations. RAM shows the lowest one-second sample of available system memory, including the near-limit probe where applicable.

| Context | K / V | Batch | Mapped expert layers | Short | Two-file | Generation tokens/s | Request seconds | Cache MiB | RAM MiB |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 32K control | FP16 / FP16 | 512 | 3 | 19/20 | 3/3 | 35.43 | 495.48 | 800 | 1,515 |
| 32K control | Q8 / Q8 | 512 | 3 | 18/20 | 3/3 | 33.97 | 512.54 | 425 | 1,855 |
| 32K | FP16 / Q8 | 512 | 3 | 14/20 | 3/3 | 34.85 | 478.05 | 650 | 1,637 |
| 32K | Q8 / FP16 | 512 | 3 | 17/20 | 3/3 | 35.54 | 486.12 | 575 | 1,722 |
| 64K resident control | Q8 / Q8 | 256 | 3 | 18/20 | 3/3 | 33.78 | 532.92 | 850 | 1,526 |
| 64K control | Q8 / Q8 | 384 | 3 | 18/20 | 3/3 | 34.15 | 515.06 | 850 | 1,413 |
| 64K | Q8 / FP16 | 384 | 4 | 18/20 | 3/3 | 33.65 | 533.43 | 1,150 | 1,499 |
| 64K | FP16 / FP16 | 384 | 6 | 18/20 | 3/3 | 30.40 | 574.03 | 1,600 | 1,630 |

At 32K, FP16 values with Q8 keys solved both `standings` and `highlight` but lost `stock_batches`, `icon_bytes` and `cache_misses`. FP16 keys with Q8 values also missed those three, plus `migration_order`, `standings` and `offer_fills`. The latter configuration generated fewer tokens, which helped elapsed time despite lower generation throughput. The better mixed combination advanced to 64K alongside the original full precision cache.

At 64K, Q8 missed `standings` and `highlight`. Mixed missed `stock_batches` and `highlight`. Full FP16 missed `stock_batches` and `offer_fills`. The three configurations differ in expert placement as well as cache precision. The 64K results cannot isolate a precision effect. These are replays on a small development bank. Use fresh repairs before drawing wider conclusions.

## How it fit

The 64K Q8 batch 384 control had only 113 MiB above the 1,300 MiB acceptance floor. Mixed adds 300 MiB of cache, full FP16 adds 750 MiB. We used the existing file-backed CPU mapping for selected expert projections, keeping the weights, engine, draft and router unchanged. Adding layer 32 to layers 33, 38 and 39 reduced the CUDA model buffer from 10,359.55 to 10,041.55 MiB. Mapping layers 35 and 36 as well reduced it to 9,473.55 MiB. These changes applied only to the isolated processes. The extra CPU work can alter both timing and answers.

| 64,481-token recall at batch 384 | Cold seconds | Edited ending | Repeat |
| --- | ---: | ---: | ---: |
| Q8 / Q8 control | 253.43 | 2.52 | 1.09 |
| Q8 / FP16 | 257.61 | 2.55 | 1.08 |
| FP16 / FP16 | 265.11 | 4.46 | 2.39 |

Each near-limit probe tests three codes in repeated filler, once per configuration. This measures capacity and reuse. It gives limited evidence about long coding sessions.

## Reproduction

Run `python3 -B -m jetson.ista146.report` and `python3 -B -m unittest discover -s jetson/ista146` offline. The [screen](screen.py) ran three alternating blocks per comparison, AB, BA, AB. Each used the frozen [Round 144 prompts and grading rules](../ista144/README.md) with a fresh process per arm, greedy decoding, zero presence penalty, 512 thinking tokens for short repairs and 4,096 for two-file projects. Each task had one cold attempt. Request totals exclude model loading, offline grading and recall. Generation rates divide all generated tokens by summed generation seconds.

For an authorized replay follow the [device procedure](../../AGENTS.md#run-jetson-experiments-safely). Build a new private directory with `python3 -B -m jetson.ista146.bundle "$scratch" mixed` or use `capacity`. Stage only its contents in a new runtime runs directory and launch `nohup bash run >events 2>errors </dev/null &` under umask 077. Check exit, restoration, manifests and gateway. The one-second guard stops below 1,200 MiB or at 75 °C. Inspect the actual cache and batch allocations before accepting results.

Keep answers private. The [local review helper](review.py) reuses grades only for the same task and exact previously reviewed answer digest. Inspect all new synthetic edits before supplying the displayed review digest to the restricted grader. The [report](report.py) checks grades against answer hashes, rendered token counts, effective allocations, dispatch, memory, temperature, reuse and restoration.
