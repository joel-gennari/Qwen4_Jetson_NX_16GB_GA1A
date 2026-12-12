# Context capacity estimate · 2026-12-12

**Start with 40,960 tokens, a 512-token physical batch and FP16 caches.** Keep one slot and the 1,024 logical batch. Use about 36K of synthetic source, including the changed-question and edit probes. If all four pass and sampled available memory stays above 1,850 MiB throughout, a separate 49,152-token trial with 44K of source is reasonable. This proposed staging margin allows for another 200 MiB of cache growth and 450 MiB of other growth before the 1,200 MiB stop. It is an estimate. Run the [guard](../tune/monitor.py) on the isolated server, with no overlapping compiler or chat. Keep the 32K fast profile available.

| Slot capacity | Target FP16 cache | Increment over 32K | Projected available at 512 physical batch | At 1,024 physical batch |
|---:|---:|---:|---:|---:|
| 32,768 | 800 MiB | — | 2,258 MiB observed | 1,640 MiB observed |
| 40,960 | 1,000 MiB | 200 MiB | 2,058 MiB | 1,440 MiB |
| 49,152 | 1,200 MiB | 400 MiB | 1,858 MiB | 1,240 MiB |

Only the first row has observed low-water samples, from [T5/512](../../results/2026-12-12/context-05/next.csv) and [T6/1024](../../results/2026-12-12/lab-06/t6.csv). The builds and workloads differ. Other rows subtract just the target payload growth. Longer attention masks, workspaces, prefix checkpoints and page residency can reduce available memory further. For example, a single FP16 49,152 × 1,024 mask needs 96 MiB, up 32 MiB from 32K. A short idle check can miss the low point during a prefix change.

Read-only GGUF inspection on the Orin and pinned llama.cpp revision 1f48d0c2dfbd2677bfd728649b71ef49e93afa80 gave the following sizing inputs.

- The [IQ1_M target](../../portability/baseline.json) has 40 regular layers plus one unused MTP layer. Ten regular layers have full attention. Each stores 2 heads × (256 key + 256 value) plus 128 raw and 128 pooled index elements per token. At two bytes per element that gives 25 KiB per token across ten layers. The other 30 use recurrent state. See src/models/qwen4exp.cpp, src/llama-model.cpp and src/llama-memory-hybrid-idx.cpp.
- All five Q8 DFlash2 layers use a 2,048-token sliding window. The default bounded cache adds the physical batch and pads to 256 positions. It does not scale with these three slot lengths. See common/common.h, common/speculative.cpp, src/models/dflash.cpp and src/llama-kv-cache-iswa.cpp.
- Optional second experiment only if FP16 is too tight. Q8_0 K and V would use about 638 MiB at 49,152 target positions assuming 34 bytes per 32 values including the index keys. Changing the key type also changes the index cache. Verify backend support, generated answers, distributed lookup, edit syntax and speed before considering promotion.
