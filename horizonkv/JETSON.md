# HorizonKV on Orin NX · 27 December 2026

## Trial boundaries

The owner approved a temporary stop of idle ISTA and ordinary scratch files on the existing SSD for this experiment. No service edits, driver changes, raw storage access, boot changes or deployment. The reference board runs MAXN. The original Qwen4 boost72 and resident ISTA r144 remain separate from each disposable build.

[window.py](window.py) checks the reference owner, library pins, guard digest and boost72 manifest. It takes the existing switch lock and calls the installed peer’s idle check and stop procedure. Only after that does it acquire the experiment lock, require free ports and run each step under the [one-second guard](../jetson/tune/monitor.py). Limits are 75 °C and 1,200 MiB available. The detached supervisor releases the lock before restarting and verifying the original owner in a finally block. A forced kill or power failure can bypass that block. In that event check the lock, processes, temperatures and [owner recovery procedure](../ga1a_os/ISTA_RESIDENT.md) before proceeding.

[build.sh](build.sh) copies four pinned stock GGML libraries from the reference SM87 build. It compiles the patched llama.cpp objects separately and links against those copies. The [synthetic graph checks](check.py) require a CUDA compute allocation. [models.py](models.py) hashes both weight files for each model and uses a fresh process and private scratch directory per arm. [probe.cpp](probe.cpp) uses CUDA0, lazy mmap for PLE, three CPU expert layers for ISTA, one sequence, no drafter and greedy generation. The two models have different weights and placement. Compare within a model.

## What counts as a pass

First compare stock FP16 and paged attention with identical inputs and batch sizes. Require the synthetic gates in the [offline protocol](README.md), exact six-digit recall, verified paging and successful owner restoration. The prompt places the code at the start, then filler and the question at the end. It uses 2,304 input tokens in an 8,192-slot context. Six output digits are too short to estimate sustained throughput. Prefill covers the first process call through synchronisation. Decode includes greedy selection and feeding each output token back through the model. Loading and weight verification are excluded.

The first screen is a feasibility check. For the revision, isolate decoded-block reuse, then shared staging, then increase batch size. Check their effect on Qwen4 before comparing the revised implementation with ISTA. A diagnostic latency over 1.25 times the same-batch resident control in either phase is a reason to hold promotion. Passing this screen would still require three alternating pairs on longer inputs, independent coding tasks and comparison with the installed Q8 plus drafting workflow. No defaults change.

## Reproduction

Use only in an approved window after checking the active owner and the [device procedure](../AGENTS.md#run-jetson-experiments-safely). Make a fresh owner-only directory directly under the device home with prefix `horizonkv.`. Copy only this project directory, `jetson/tune/monitor.py` and `jetson/boost72.sha256`, preserving relative paths. Export the pinned llama.cpp commit from the trusted reference checkout into an empty `raw` subdirectory. Within the disposable lab use the following commands.

```sh
umask 077
ulimit -c 0
python3 -IB horizonkv/prepare.py raw src
nohup bash -c 'python3 -IB horizonkv/window.py qualify; echo $? >trial.exit' >trial.log 2>&1 </dev/null &
```

Check the exit receipt, each step's guard CSV, layer counts and library mappings. Confirm the same resident profile with the status command and `ga1a doctor`. Keep raw logs private. The temporary layer files are unlinked immediately. Check for remaining processes before removing the disposable lab.

## First Jetson screen

The first port used the graph at `f0d6416` and an eight-token microbatch. Its disposable libllama hash was `77de366825315c57294327cebda65b5aaf0f5473984c84183bb5710cfebedecf`. CUDA synthetic controls matched 67/67 and 258/258 top logits, with relative L2 errors 0.00010158 and 0.00105361. Both real probes mapped all five libraries from the isolated build. Ten unlinked layer files were open during each paged run. All four responses matched the six digits exactly.

| Model | Cache | Prefill s | Six-token decode s | Min available MiB | Peak °C |
| --- | --- | ---: | ---: | ---: | ---: |
| Qwen4 | Resident FP16 | 39.72842 | 0.39066 | 4319 | 47.406 |
| Qwen4 | Initial paging | 111.10406 | 0.83919 | 4414 | 46.656 |
| ISTA | Resident FP16 | 52.11053 | 0.47990 | 3541 | 47.500 |
| ISTA | Initial paging | 124.98255 | 0.94314 | 3502 | 46.687 |

The guard samples are per process, from the creation through last write of that arm's private log, at one-second resolution. The target KV buffer fell from 160 to 0.02 MiB. The indexer remained 40 MiB. GPU and host compute buffers went from 8.08 and 0.46 MiB on Qwen4 (8.08 and 1.03 on ISTA) to 37.13 and 36.31 MiB. Graph splits increased from 2 to 22 and 8 to 28 respectively. System memory did not improve consistently. One run per arm does not establish a throughput change.

The control and candidate both ran without the installed drafter. The short prompt and 8K reservation do not demonstrate a capacity need. This screen rejected the first implementation for latency. The original owner was restored and checked after building and again after the screen.

## Revision

The second disposable libllama hash was `0ef27138ebbfcb813a55fdcbfbae872cccaf440854cb0881d39987a2e6b4d360`. The revised LRU holds one decoded copy of each cold block in FP16. The on-disk representation remains INT8. This adds about 19.8 MiB to the ten-layer cache at full occupancy. The decoded-only diagnostic sets GA1A_HKV_PER_QUERY to retain separate query slices. Shared staging uses a single bank of rows and independent per-query masks. It pools no scores across queries. The wide variant additionally raises the microbatch to 128 for 8K slots.

| Revised CUDA synthetic graph | Matching top choices | Relative logit L2 |
| --- | ---: | ---: |
| 529 tokens, batch 8 | 67/67 | 0.00036239 |
| 2,057 tokens, batch 8 | 258/258 | 0.00107532 |
| 2,305 tokens, batch 128 | 19/19 | 0.00139230 |

The separate CPU staging stress test on the Jetson first filled a 65,536-token layer and selected 512 historical blocks plus the tail. Relative attention L2 against direct FP32 was 0.003960. Then the fixture moved the selection through eight steps per condition. Values below are totals for a single layer. The same workload ran in both graph checks. Full replacement uses disjoint contiguous ranges. Partial replacement advances a sorted strided list. Linux can retain recently written pages, so these counts and times do not measure physical SSD throughput.

| Changed blocks per step | Block reads in 8 steps | Gather ms in short check | Gather ms in long check |
| ---: | ---: | ---: | ---: |
| 0 | 0 | 5.187 | 4.786 |
| 32 | 256 | 10.610 | 9.380 |
| 512 | 4,096 | 83.694 | 83.315 |

The number of reads depends on selection order and locality. Even this favourable full-replacement pattern costs over 10 ms per layer before attention. No measurement here establishes the frequency of that pattern on a real long coding prompt.

| Model | Mode | Batch | Prefill s | Decode s | Block reads | Min available MiB | Peak °C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Qwen4 | Decoded LRU | 8 | 61.00932 | 0.52422 | 4495 | 4403 | 47.093 |
| Qwen4 | Shared | 8 | 42.53185 | 0.53262 | 4496 | 4432 | 48.437 |
| Qwen4 | Resident FP16 | 128 | 12.62126 | 0.42538 | 0 | 4148 | 48.156 |
| Qwen4 | Shared | 128 | 13.42752 | 0.54662 | 4494 | 4201 | 47.593 |
| ISTA | Shared | 8 | 55.02489 | 0.61686 | 4494 | 3601 | 47.437 |
| ISTA | Resident FP16 | 128 | 13.53797 | 0.50239 | 0 | 3131 | 47.906 |
| ISTA | Shared | 128 | 14.09030 | 0.62682 | 4494 | 3330 | 47.718 |

All seven runs produced exactly the requested six digits. The shared batch-8 graph reserved 17.25 MiB on CUDA and 16.40 MiB on the host for Qwen4. At batch 128, the Qwen4 decode ratio was 1.285 and ISTA was 1.248, barely inside the diagnostic limit. The memory samples reflect the entire system, including variation in the file cache. These screens cannot establish a sustained speed or memory advantage. Run `python3 -B -m horizonkv.report trial.log` on the completed revision log to check the decisions from the unrounded ratios.

## Sustained decode diagnostic

Increasing the history tests a different failure mode. At 2,304 tokens the history older than the latest 512 rows fits within 512 four-token LRU entries per layer. At 4,096 tokens it no longer fits. The working hypothesis is that frequent replacement of cold blocks makes synchronous CPU staging impractical even with decoded reuse.

Use the verified revision in the same isolated lab, with a new private job and the same guarded window procedure, selecting `stress` in place of `qualify`. Each model gets an FP16 control and a paged run at 8,192 slots, batch 128, 4,096 prompt tokens and 96 fixed follow-up tokens, one at a time. Compare the most likely token at each position and feed the same preselected continuation to both arms. Predictions stay in memory. Each timed step includes fetching the vocabulary scores, checking finiteness, choosing the maximum and processing one supplied token. This measures matched decode work, not free-running completion quality.

Run control then candidate, reverse the order, then repeat the first pair. Stop that model early if the candidate takes more than twice the control's decode time or agrees on fewer than 90 of 96 predictions. An early stop is a failure screen only. For three complete pairs use summed tokens divided by summed time per arm. Hold promotion if either phase exceeds 1.25 times matched control time. Stop on guard or placement failure and restore the initial service.

### Decision · retain the existing runtimes

All six pairs completed. The revised pager missed the decode limit every time. Per-step comparisons are repeated measurements on the same synthetic sequence. Each pair fed 96 identical follow-up tokens to each model. These are not independent tasks, a coding score or the generation rates of the installed services.

| Model | Pair | First | Resident prefill s | Paged prefill s | Resident decode s | Paged decode s | Matches |
| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| Qwen4 | 1 | Resident | 21.96236 | 25.09395 | 5.99315 | 9.42252 | 95/96 |
| Qwen4 | 2 | Paged | 22.00544 | 25.11863 | 5.99006 | 9.36091 | 95/96 |
| Qwen4 | 3 | Resident | 21.90776 | 25.08154 | 6.00028 | 9.42533 | 95/96 |
| ISTA | 1 | Resident | 22.67697 | 25.92607 | 7.14609 | 10.48935 | 94/96 |
| ISTA | 2 | Paged | 22.80298 | 25.96842 | 7.12535 | 10.50253 | 94/96 |
| ISTA | 3 | Resident | 22.85988 | 25.74100 | 7.16773 | 10.48683 | 94/96 |

| Model and cache | Total prefill s | Total decode s | Steps/s | Minimum available MiB | Peak °C | File block reads per run |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Qwen4 FP16 | 65.87556 | 17.98349 | 16.01 | 4080 | 48.406 | 0 |
| Qwen4 paged | 75.29412 | 28.20876 | 10.21 | 4203 | 47.968 | 185020 |
| ISTA FP16 | 68.33983 | 21.43917 | 13.43 | 3222 | 48.750 | 0 |
| ISTA paged | 77.63549 | 31.47871 | 9.15 | 3250 | 48.000 | 184662 |

Use `python3 -B -m horizonkv.report stress.log` with the private completed window output to recompute totals. File reads cover prefill and decode together across ten layers. At 4,128 bytes per block that is about 728 MiB read per Qwen4 run and 727 MiB per ISTA run through the file API. The KV files themselves hold about 41 MiB at 4,192 tokens. Repeated reads, dequantisation, staging and backend synchronisation all sit on the attention path. This experiment does not isolate physical NVMe time.

Shared prefill contained the prompt penalty to 14.3% on Qwen4 and 13.6% on ISTA. Decode still took 56.9% and 46.8% longer respectively. The whole-system minima differed by 123 and 28 MiB. Small differences in available RAM are sensitive to Linux caching and do not measure a guaranteed capacity gain. Enlarging the LRU to hold this particular history would consume more memory and move the same limit to a longer prompt.

Keep the project as an experimental reference. Do not deploy this synchronous design or extrapolate the 8K reservation to a real 64K or 1M workload. No real 64K capacity test, persistent resume, DFlash integration or independent coding trial was attempted after the latency failure. Reconsider only for a demonstrated capacity need with a different data path, such as keeping selected pages on the GPU and transferring only missing blocks. All four detached windows exited successfully. The original enabled r144 service, authenticated gateway, library paths and boost72 manifest were verified after testing.
