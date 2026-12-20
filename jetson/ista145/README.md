# Round 145 · What slowed ISTA at 64K?

**Batch 384 recovered about half the coding time gap. The extra failed repair followed Q8 cache precision.** Keep the installed 64K batch 256 profile for its memory margin. Use `/model ista32` for short coding work where the original speed and accuracy matter. Batch 384 is the most promising candidate for long inputs.

## Matched coding replays

We replayed the [Round 144 bank](../ista144/README.md) on the same 16 GB Orin NX in MAXN. Each configuration got a single cold attempt on each of 20 short repairs and three two-file projects. All tasks were previously used. We changed both batch and microbatch together. The 32K FP16 row comes from Round 144. The other four rows are new runs, including a repeat of the installed 64K setting. Times exclude model loads and grading.

| Context and KV type | Batch | Short | Two-file | Prompt time | Generation tokens/s | Total time | Min available MiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 32K FP16 | 512 | 19/20 | 3/3 | 97.35 s | 35.43 | 495.48 s | 1,515 |
| 32K Q8 | 512 | 18/20 | 3/3 | 98.16 s | 33.97 | 512.54 s | 1,855 |
| 64K Q8 | 256 | 18/20 | 3/3 | 110.75 s | 33.78 | 532.92 s | 1,526 |
| 64K Q8 | 320 | 18/20 | 3/3 | 103.30 s | 33.69 | 531.05 s | 1,458 |
| 64K Q8 | 384 | 18/20 | 3/3 | 100.35 s | 34.15 | 515.06 s | 1,413 |

The [router](../ista133/router.py) caps short prompt fills at 128 tokens. [Repair split boundaries](../ista134/router.py) also use that cap. All 20 short prompts were 337–453 tokens. At 32K and batch 512, switching keys, values and index keys together to Q8 reproduced the incorrect initial rank in `standings`. Every Q8 setting returned the same visible answer for each short task. All profiles missed `highlight`. This isolates the extra miss on this bank. It cannot distinguish keys from values or predict an accuracy loss on unseen tasks.

The two-file prompts were 3,600–3,633 tokens. At 64K, moving from 256 to 384 saved 10.41 seconds of prompt time across the suite. Generation also changed, with 102 fewer tokens and slightly higher throughput. Two-file time fell from 137.75 to 119.65 seconds, while short time stayed near 395 seconds. Batch 384 beat 256 on two of three blocks. The second block was slower. Even the fastest 64K configuration took 4.0% longer overall than 32K FP16.

## Near the input limit

| 64,481-token recall | Cold | Edited ending | Repeat |
| --- | ---: | ---: | ---: |
| [256, earlier screen](../ista143/README.md) | 322.82 s | 3.88 s | 2.35 |
| 320 | 266.77 s | 2.62 s | 1.20 s |
| 384 | 253.43 s | 2.52 s | 1.09 s |

Both candidates recalled all three codes, including the changed ending. One probe per setting gives a preliminary timing only. The table above for coding includes the minimum available memory across the entire monitored process, including recall. The 1,300 MiB acceptance floor leaves just 113 MiB of margin at 384. Repeat near-full runs with synthetic source files and sustained edits before promotion. A 64K FP16 cache would need about 750 MiB more than Q8, exceeding the measured margin.

## Verification

Run `python3 -B -m jetson.ista145.report` and `python3 -B -m unittest discover -s jetson/ista145` from the checkout. The [receipts](../../results/2026-12-20/lab-145/comparison.json) include effective batch sizes, KV allocations, dispatch, thermal samples, timing and answer digests. Reuse a previous grade only for the same task and SHA-256. Review each new synthetic edit locally before using the [restricted pair grader](../ista144/review.py). No retries or corrections.

The [screen](screen.py) starts a new process per block and setting, retaining the original weights, engine, router, sampling and token budgets. The three block orders are 320/384/256/512, 512/256/384/320 and 256/320/384/512. Only 512 uses 32K. The one-second guard stops at 75 °C or below 1,200 MiB. The exclusive trial restores the idle resident on exit.
