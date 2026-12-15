# What changes with compression and SSD use?

## Model quality · 2026-12-15

All three downloads come from the [same Qwen4-35B-A3B release](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/tree/3260a77d6f04ad2a5b227b1915b6a1d148140fad). The router still selects experts for each token. None of the three prunes experts. Quantization rounds weights to save memory and bandwidth. Different tensors get different precision, even within one file. For example, only 16 of the 120 main routed expert matrices in IQ1_M are stored as IQ1_M.

| Version | Main file in decimal GB | [Unsloth evaluation](https://unsloth.ai/docs/models/qwen4#quantization-benchmarks) | [KarLexAI recheck of Unsloth files](https://huggingface.co/KarLexAI/Qwen4-35B-A3B-GGUF) |
| --- | ---: | ---: | ---: |
| BF16 reference | — | 95.3% | 92.8% |
| IQ1_S | 9.75 | 89.6% | 86.3% |
| IQ1_M | 10.83 | 93.4% | 88.9% |
| IQ2_XXS | 11.88 | 93.6% | 89.8% |

Each compressed version also needs the same 11.52 GB n-gram table. These are disk sizes. Code, work buffers and conversation state also take RAM.

Unsloth used 300 questions, four samples each, with thinking enabled across GSM8K, MATH500, CRUXEval-O and MMLU-Pro. Compare within each column. These scores cannot tell us the percentage of coding ability retained. IQ1_M gives up 1.9 and 3.9 percentage points versus BF16 in the two reports. IQ2_XXS gains 0.2 and 0.9 points over IQ1_M while using about 1.05 GB more. No full precision run was made on our Jetson. The raw runtime defaults to thinking off, and nuanced coding tasks can be much harder than the examples here.

### Why check the next two precisions?

[KarLexAI’s H100 measurements](https://huggingface.co/KarLexAI/Qwen4-35B-A3B-GGUF) for the Unsloth files give **88.0% for IQ1_M, 91.0% for IQ2_XXS and 92.7% for IQ2_XS** on CRUXEval-O alone. That is a gain of 3.0 or 4.7 percentage points over our reference. This measures prediction of code output on 75 questions with four samples each. It cannot establish a gain on repository repairs. The four-point gap in Unsloth’s mixed scores uses the smaller IQ1_S as its starting point.

The [Orin NX trial](quality/variants61/README.md) compared the first two directly on patch selection. The [follow-up](quality/repair62/README.md) isolated the CUDA library on IQ2_XXS and tested complete functions on both precisions. Use the main file size and measured runtime headroom for the next memory screen. The KarLexAI files with similar names use a different allocation between the main weights and the mapped table.

The Q8_0 or Q4_K_M draft is a separate, small assistant to the main model. It proposes likely text in advance. The main model checks those proposals. Restricting the drafter's vocabulary leaves the main vocabulary available. When a draft misses, the system has spent time on a rejected proposal. Different verification batches can still change floating-point decisions and the subsequent answer. Measure output differences instead of assuming equality.

## Which open release used the SSD?

- [MiniMax MFlashKV, 2026-12-07](https://www.minimax.io/blog/mflashkv-open) matches the timing and the direct SSD read claim best. It stores attention keys and values for past tokens and fetches selected blocks into the accelerator. The reported throughput depends on the workload and the cache kept in fast memory. It does not move the entire model to disk. The [reference build](https://github.com/MiniMax-AI/MFlashKV#build) targets x86-64 with Hopper-class or newer NVIDIA hardware and dedicated NVMe access. Our ARM64 Ampere module falls outside that configuration.
- [Colibri](https://github.com/JustVugg/colibri) is an independent project that streams cold expert weights for GLM models from NVMe. [Magnitude](https://github.com/magnitudedev/magnitude) also explores keeping weights on SSD. Neither establishes a speed gain for Qwen4 on this board. No first-party GLM release matching both clues was verified.
- Our setup already maps the shared n-gram table with llama.cpp. Linux can keep recently used pages in memory and read missing ones from NVMe. This frees room for weights. Moving frequently used weights to SSD adds read latency. At 40 tokens/s, the whole budget per token is 25 ms. Even 100 MB of uncached data per token would require 4 GB/s sustained before allowing for random access, compute or contention. That is an illustrative calculation, not a device measurement.

See the [hardware review](HARDWARE.md) for the original decision to keep Linux, CUDA and the current power mode.

## Actual cache footprint and MFlashKV decision

The operator confirmed MiniMax as the likely source. A [startup probe](jetson/cache_probe) with the chosen settings produced the [allocation log](results/2026-12-12/coding-02/cache8k/allocations.txt). At 8,192 context and a single sequence, the main model has **160 MiB** of FP16 attention keys and values across ten layers. The indexer holds another **40 MiB** of keys. The separate drafter holds **11.25 MiB** of sliding-window cache. Even hypothetically moving all three is only 211.25 MiB, around 1.35% of the 15,643 MiB reported on the board. A functioning implementation needs hot data and buffers in RAM. The separate 69.81 MiB recurrent state, 9,576.77 MiB main GPU weights and 400.71 MiB draft GPU weights are outside that figure. These are buffer allocations on a shared-memory device. The mapped file sizes do not measure resident memory.

[MiniMax's announcement](https://www.minimax.io/blog/mflashkv-open) says M4 selects attention blocks two layers ahead so reads can overlap computation. It reports matching in-memory latency on that architecture. Extra simultaneous requests can increase total throughput. Our Qwen4 graph selects blocks at the layer where it uses them. Its own indexer offers a possible research direction, but the same prefetch lead time is unproven. The open NVMe engine is only part of the solution.

**Decision.** Keep the current cache resident. No changes to NVMe drivers or disk ownership. The target plus index scale at 25 KiB per configured token in this setup. At the same layout, 32,768 tokens would be about 800 MiB and 131,072 about 3.125 GiB. These are extrapolations, not tests of those contexts. If file-sized prompts become limiting, measure warm prefix reuse, then try lower-precision keys and values with retrieval checks before developing an SSD tier.

## What worked on this board

On the [live API](results/2026-12-12/coding-02/live/prefix.jsonl) the first synthetic lookup took 8.07 seconds. A different question with the same long prefix reused 1,258 of 1,390 input tokens in the current slot. The correct three-token reply took **1.09 seconds**. Repeating that second request with `cache_prompt: false` took **8.05 seconds**, also correct. That is one short-response comparison, primarily measuring prompt processing. It does not imply faster sustained generation. In a client, use `cache_prompt: true` with the same conversation prefix, keep stable file content first and put the changing question last. Interleaving unrelated prompts, unloading or switching profiles can lose that reuse. This measured path uses llama.cpp and RAM.
