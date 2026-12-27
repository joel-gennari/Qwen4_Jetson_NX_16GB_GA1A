# 128K hybrid trial · 27 December 2026

**Keep ISTA 64K Quick as the default.** The hybrid saved 340 MiB of allocated cache at 128K. Both fully resident 128K controls fit on the reference Orin NX 16 GB in this isolated workload and finished faster. Nothing here qualifies a 128K service with drafting.

## What ran

The [builder](prepare.py) patches a disposable copy of llama.cpp at 1f48d0c2dfbd2677bfd728649b71ef49e93afa80. The [hybrid](hybrid.h) keeps the stock Q8_0 writes and fused sparse attention for the first 65,536 tokens. It then reuses the oldest slots in order. Before overwriting any member of a four-token block, it saves all four original rows in a private, unlinked SSD file. Each block is 4,352 bytes, preserving Q8 scales and rotated K/V bytes. This adaptation of the HorizonKV port avoids requantising the original data. The OS can cache file pages. Counts below measure logical reads, not physical SSD traffic.

The original indexer selects rows over the entire logical history. A CPU graph operation remaps those selections, preserving padding and the query masks. It loads each selected cold block once per batch and layer. The stock scatter depends on the remapped IDs so it cannot overwrite rows before their capture. The newest 64K use 680 MiB, staging for up to 32,768 older rows adds 340 MiB and the resident 128K index adds 340 MiB. Total allocated cache is 1,360 MiB versus 1,700 MiB resident. At full capacity the temporary files occupy about 680 MiB. The fixed staging area trades away half the potential 680 MiB saving. A wider cold selection fails closed. Only a single fresh, append-only sequence with aligned full batches through 64K was tested. No shifting, speculative rollback, persistent sessions or service integration.

## Procedure and results

Use the [device procedure](JETSON.md#trial-boundaries) and [guarded window](window.py) with the original owner idle and temporary SSD use authorised. Each action ran detached in MAXN. The graphs action built the isolated library, ran smoke and long, and restored the owner. The scaled Q8 ring matched resident logits to eight decimal places of relative L2 error and matched 258/258 and 19/19 top choices on the two CUDA graphs. The earlier FP16 checks also passed.

The [real probe](probe.cpp) and [runner](longrun.py) used identical verified weights within model, batch 128, no drafter and the same library with paging disabled for controls. Each fresh 131,072-slot process consumed 130,944 prompt tokens, then the last 96 prompt tokens one at a time with finite logits checked, then generated six tokens greedily. The lookup code preceded repeated filler. All ten runs returned the exact code at 131,046 tokens. No private input, code edits or independent quality bank. Recurrent state can also carry information, so recall alone cannot establish which rows mattered.

Run `python3 -B -m horizonkv.summary128 horizonkv/measurements128.txt` to check the [aggregate evidence](measurements128.txt). The action order was qwen4 then ista for each mode, hybrid/resident then resident/hybrid. Two additional hybrid windows finished before wrap-up. The final resident repeats were cancelled. Only the two complete pairs per model enter this diagnostic table. Throughput divides total tokens by summed phase time. Wall time covers both probe processes including loads and excludes hashing and service switches.

| Model and mode | Prompt tokens/s | Forced steps/s | Greedy tokens/s (12 tokens) | Wall s | Min available MiB | Peak °C |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Qwen4 IQ1_M resident | 172.02 | 12.62 | 12.66 | 1581.95 | 2422 | 51.09 |
| Qwen4 IQ1_M hybrid | 162.97 | 10.83 | 10.98 | 1668.90 | 2819 | 50.81 |
| ISTA IQ2_S resident | 172.30 | 10.96 | 11.06 | 1590.19 | 1484 | 51.34 |
| ISTA IQ2_S hybrid | 164.04 | 9.61 | 9.81 | 1669.34 | 1848 | 50.69 |

Every Qwen4 hybrid run read 6,290,661 blocks across ten layers and peaked at 19,364 staged rows per layer. ISTA read 6,248,171 and peaked at 18,320. The third hybrid runs took 8.86432 and 9.96242 seconds for 96 steps respectively. All owner restorations succeeded. The boost72 manifest and authenticated ISTA 64K gateway were verified after the trial. The lab was removed.

Both phase times stayed within the 1.25× diagnostic limit. Forced throughput retained 85.8% on Qwen4 and 87.7% on ISTA. The two completed pairs fall short of the three required for a performance claim. The [installed ISTA](../jetson/ista144/README.md) and [boost72](../jetson/speed71/README.md) use drafting, other prompt lengths and different workloads. Their rates are unsuitable as direct controls. Keep the lab archived. Revisit only if memory pressure prevents a desired long-context workload from fitting. A deployment decision would require a guarded comparison with the actual drafter, representative histories and independent quality checks.
