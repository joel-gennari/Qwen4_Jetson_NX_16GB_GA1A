# Round 147 · Native 128K ISTA with drafting

**Keep ISTA 64K Quick.** Native 128K passed the near-limit retrieval test with drafting enabled. The configuration that fit the memory budget lost six short repairs and 14.5% of generation throughput. Both profiles passed all three two-file projects. The comparison changes context capacity and expert placement together. It cannot isolate the effect of context size on accuracy.

## Matched runs on 27 December 2026

The Orin NX 16 GB in MAXN ran the installed IQ2_S weights and BF16 table, CUDA 129, engine 130, router 134, four-token DFlash2 with Q8 draft, n-gram speculation, two context checkpoints, Q8_0 K/V and index, batch and microbatch 256. No HorizonKV or SSD paging of KV. The [isolated runner](screen.py) starts from the verified 64K settings. Only the trial processes use the larger slot and modified expert placement.

The 64K control maps expert projections in layers 33, 38 and 39 to CPU memory. Doubling native KV adds 850 MiB, exceeding the available margin above the 1,200 MiB hard stop with three mapped layers. We skipped that unsafe configuration. Based on [Round 146](../ista146/README.md), mapping 32, 35 and 36 too lowers the CUDA weight allocation by 886 MiB. It also moves more computation onto the CPU and can change model outputs.

| Matched measurements | 64K control | 128K six mapped layers |
| --- | ---: | ---: |
| Main and index cache | 850 MiB | 1,700 MiB |
| Short repairs solved | 18/20 | 12/20 |
| Two-file projects solved | 3/3 | 3/3 |
| Generation tokens/s | 33.72 | 28.82 |
| Prompt seconds | 110.77 | 131.09 |
| Total request seconds | 533.73 | 627.23 |
| Accepted / proposed drafts | 10,266 / 15,872 | 10,274 / 15,964 |
| Lowest available MiB | 1,503 | 1,574 |
| Highest °C | 51.06 | 51.47 |

The [frozen Round 144 bank](../ista144/README.md) was replayed in three paired blocks, 128/64, 64/128, 128/64. Identical cold prompts, seed one, greedy coding route, zero presence penalty, 512 thinking tokens within 1,024 total for repairs and 4,096 within 5,120 for projects. One attempt each. Generation rates divide total generated tokens by summed generation time. Request time includes input counting and prompt processing. Loads, grading and the separate recall test are excluded. Memory and temperature include the recall test. All responses finished normally. Draft acceptance stayed near 64%. The additional misses were stock_batches, migration_order, choose_jobs, icon_bytes, cache_misses and slot_ids. These are regression results on previously used tasks.

## Five-layer follow-up

A fresh bundle with an empty five marker in its private root returned layer 35 to the GPU. The [eight-task screen](../../results/2026-12-27/lab-147/five.json) solved 8/8 at 29.79 tokens/s. On that block 64K solved 7/8 at 33.31 and six-layer 128K solved 5/8 at 28.72. The follow-up fell below 95% of the control rate, so it stopped after block one. Minimum available memory was 1,392 MiB and peak temperature was 50.78 °C. This small result cannot establish full-bank quality or near-limit capacity. Returning another comparable layer would risk crossing the 1,200 MiB guard. Leave this as a research result. Both windows restored the authenticated 64K service and the boost72 manifest passed verification.

## Near-limit test

At 128K the synthetic prompt contained 130,027 rendered tokens with 1,024 tokens reserved for the response. All three responses correctly reported the start, middle and end codes. The fresh request took 705.456 seconds including 703.101 seconds of prompt processing. Editing the last code reused 129,771 tokens and took 4.475 seconds. Repeating it reused 130,023 and took 2.562 seconds. These warm times depend on keeping the same slot and prefix. Retrieval of three values gives limited evidence about reasoning over large repositories. The matched coding prompts all fit 64K.

## Reproduction

Use the [reference device procedure](../../AGENTS.md#run-jetson-experiments-safely) and an authorised idle-owner window. Generate a private bundle with `python3 -B -m jetson.ista147.bundle NEW_DIRECTORY`. Only the synthetic prompts and transport helpers go to a fresh private directory outside the runtime. Launch its run script detached, capturing stdout as events and stderr separately. The switch lock, idle check, exclusive experiment lock, loopback API, one-second monitor and automatic restoration come from the existing service. Only the test client's HTTP timeout was extended for the long request. Check for zero exit, restored owner, routing, four-row dispatch and graph hits. The hard limits are 75 °C and 1,200 MiB, with a 1,300 MiB acceptance floor.

Keep generated replies in a disposable private folder. [Review](review.py) checks output digests against earlier restricted grades. Inspect novel answers before passing the exact review digest to the restricted local grader. The [collector](collect.py) uses raw event rows and filtered batch and cache lines prefixed by block directory. Only [aggregate receipts](../../results/2026-12-27/lab-147/comparison.json) enter Git. Verify with `python3 -B -m unittest discover -s jetson/ista147` and `python3 -B -m jetson.ista147.report`.
