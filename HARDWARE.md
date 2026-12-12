# Qwen4 on a 16 GB Jetson Orin NX

2026-12-12 · Hardware feasibility review · UTC+11

**Keep Linux. Put the n-gram lookup table on the SSD and keep the model's experts in shared memory if they fit.** A published Orin NX Super run reached 18.8–18.9 generated tokens/s this way. The next useful question is how much precision we can retain at that speed. This review includes a read-only inventory. It includes no local model run, storage benchmark, system change.

## What is actually running

The board returned L4T R36.5.0, AArch64, Orin NX 16 GB on P3768, and a Samsung 990 PRO 2 TB serving the root filesystem. The negotiated link was PCIe 4.0 ×4 (16 GT/s per lane). Linux reported 15.28 GiB total and about 12.62 GiB available at inspection. The display manager was already inactive. CPU, GPU, file cache and runtime share this memory. Available memory fluctuates and does not guarantee a single large GPU allocation.

**The current profile is MAXN.** Mode 0 alone is ambiguous. The active profile name, standard devkit boot configuration, lack of a 40 W profile and 918 MHz GPU maximum agree. [NVIDIA's R36.5 power tables](https://docs.nvidia.com/jetson/archives/r36.5/DeveloperGuide/SD/PlatformPowerAndPerformance/JetsonOrinNanoSeriesJetsonOrinNxSeriesAndJetsonAgxOrinSeries.html) give MAXN_SUPER a 1,173 MHz GPU ceiling, up 27.8%, with essentially the same memory clock. A Super flash configuration is required. Benchmark the existing system first. Moving to Super would warrant separate work on backup, board power and cooling. Generation speed need not scale with GPU clock.

## Closest measured result

[AI Local Lab, 2026-12-05](https://ai-local-lab.com/articles/qwen4-construction-photo-report/) tested four Japanese construction photo reports, once per image, on one Orin NX 16 GB in MAXN_SUPER under JetPack 6.2. With Qwen4 UD-IQ1_S the author reported 18.8–18.9 generated tokens/s, 19.5–20.2 W board power, about 36 s to load, 12.5–13.5 GB system memory use and 42–59 s per report. There were factual mistakes and mixed languages. The workload and power profile limit transfer to this board.

The reproducible detail is **how the second file loads**. The author built CUDA llama.cpp at `0a069810e` for SM87, supplied the table as `--ple <second-shard>`, and forced `-lm mmap -lzm on`. Defaults failed in three attempts. The generic `-ot per_layer_token_embd=CPU` override also failed in that setup. CPU placement still uses shared RAM. Their 8,192-token, one-slot run included the F16 vision projector, thinking off and no explicit speculative decoding. Check the exact build's options and allocation log when reproducing this. [llama.cpp loading modes](https://github.com/ggml-org/llama.cpp/blob/master/tools/cli/README.md) distinguish mapping the file from reading eligible rows on demand.

## What the 3090 demo establishes

The likely [video](https://www.youtube.com/watch?v=Ent6Jsc4dAs) shows [llm.asm](https://github.com/alesha-pro/llm.asm). The author reports Qwen4-35B-A3B at 145–150 tokens/s with short context and multi-token prediction (MTP), with 22,398 MiB of VRAM allocated for a 64K context configuration. In the [earlier demonstration](https://www.reddit.com/r/LocalLLaMA/comments/1ybh30x/i_deleted_linux_nvidiako_cuda_c_and_libc_and/), the 528 KB executable loaded a separate 20.5 GB model. The widely quoted 44% gain came from Qwen3.6, 222.14 vs 154.43 tokens/s over 64-token generations, three runs. The custom executable in that comparison ran under Linux. This leaves the benefit of removing Linux unmeasured.

The demo targets an x86-64 PC and discrete SM86 GPU. The Jetson's ARM64 CPU, integrated SM87 GPU, shared memory and platform firmware require different boot and GPU support. The [3090's 936 GB/s](https://www.nvidia.com/content/PDF/nvidia-ampere-ga-102-gpu-architecture-whitepaper-v2.pdf) is about nine times the [NX's 102.4 GB/s](https://www.nvidia.com/en-us/autonomous-machines/embedded-systems/jetson-orin/). That ratio describes peak bandwidth only.

A more relevant engineering example is [orinfer](https://github.com/ampliq-dev/orinfer). It uses custom CUDA kernels and captures a token's operations in a CUDA graph under Linux. On a **64 GB AGX Orin**, it reports 46.8 vs 31.4 tokens/s for ordinary Qwen4 generation against llama.cpp at 1K, and 59.8 vs 43.1 with speculation. These are single runs with a roughly 28 GB configuration. The methods merit study, while the published configuration exceeds NX memory.

## Which Qwen4 fits

[Qwen's release](https://github.com/QwenLM/Qwen4) and [model card](https://huggingface.co/Qwen/Qwen4-35B-A3B) describe a 35B core with about 3B parameters active per token, plus 20B n-gram embeddings and 2B for MTP. Each of 40 layers selects eight of 256 routed experts and also uses a shared expert. Different tokens can need different experts.

The table below uses decimal download sizes and binary GiB for comparison with Linux. The margin subtracts the entire first file from 12.62 GiB available. It is a planning estimate before runtime buffers, context, page cache, temporary copies and optional vision. Some tensors can remain unloaded. Each option below also has an approximately 11.5 GB disk table.

| Unsloth build | First file | Approx. margin | Vendor score | Use |
| --- | ---: | ---: | ---: | --- |
| [UD-IQ1_S](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/tree/main/UD-IQ1_S) | 9.75 GB | 3.54 GiB | 89.6% | Reproduce the NX result |
| [UD-IQ1_M](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/tree/main/UD-IQ1_M) | 10.8 GB | 2.56 GiB | 93.4% | Best next balance of quality and space |
| [UD-IQ2_XXS](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/tree/main/UD-IQ2_XXS) | 11.9 GB | 1.53 GiB | 93.6% | Test text only with short context |
| [UD-Q4_K_M](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/tree/main/UD-Q4_K_M) | 23.7 GB | −9.46 GiB | 94.4% | Needs further offload or compression |

[Unsloth's evaluation](https://unsloth.ai/docs/models/qwen4) used 300 questions, four samples each, thinking enabled, across GSM8K, MATH-500, CRUXEval-O and MMLU-Pro. BF16 scored 95.3%. The 0.2-point gap between IQ1_M and IQ2_XXS gives little reason by itself to spend the extra 1.1 GB. Low-bit builds can repeat themselves. Evaluate real prompts, especially code and long answers.

An [abliterated build](https://huggingface.co/Qwara/Qwen4-35B-A3B-Unsloth-abliterated-GGUF) changes refusal behaviour with the same tensor sizes. [Expert pruning](https://huggingface.co/anik-jha/Qwen4-35B-A3B-16GB-GGUF) really can shrink the model. That example keeps 128 experts per layer and still activates eight. Its 12.5 GiB main file leaves almost no room here. The publisher reports 108/130 vs 114/130 LiveCodeBench successes. [Tarkh Mobile](https://huggingface.co/RTorney/Qwen4-35B-A3B-Tarkh-Mobile-GGUF) offers more aggressive 96-expert versions with a specialised mobile runtime. No NX validation was found for these builds.

## Three different uses of the SSD

1. **Look up a small part of a large table.** Qwen4 knows which n-gram rows it needs from recent tokens. [A lookup replay](https://importstatic.com/ai/qwen4-35b-a3b-engram-ssd-memory) estimates 16 rows of 72 bytes, about 1.15 kB of useful data per token. On this system's 4 KiB pages, 16 separate page reads would be 64 KiB before readahead or boundary crossings. At 20 tokens/s that is about 1.25 MiB/s. Long prompts still incur random-read latency and page-cache pressure.
2. **Move attention history to SSD.** The likely recent release is [MiniMax MFlashKV, 2026-12-07](https://www.minimax.io/blog/mflashkv-open). M4 selects blocks two layers early so transfers overlap computation. Its [paper, sections 8.1–8.2](https://arxiv.org/pdf/2612.09588#page=21) reports 99.3% of all-HBM aggregate throughput at 768 replayed sessions with 32 SSDs across four nodes and simulated draft acceptance. The weights stayed in GPU memory. The [published CUDA implementation](https://github.com/MiniMax-AI/MFlashKV#build) requires x86-64 Linux and Hopper or newer. It takes exclusive control of an NVMe controller. Our mounted system disk is unsuitable.
3. **Fetch missing expert weights.** [Colibri for GLM-5.2](https://github.com/RedlineGT/GLM-5.2) is an independent example, and [InferSSD](https://github.com/wici-ai/inferssd) lists Qwen4 support. I found no validated NX result for either. The [LookAtMyQuant 3.5 GB split](https://huggingface.co/shinmegamiboson/Qwen4-35B-A3B-LookAtMyQuant-3.5-17.1GB) is a strong match for the small-memory description. Its compact version occupies 19.93 GB on disk. The authors keep 644 frequently selected experts in memory and cache recent reads. Their fast router cuts 195.4 to 78.1 MB read per token and increases M5 Max generation from 9.8 to 13.2 tokens/s, while their three-task score drops from 83.50% to 71.99%. Their [5.3 GB split](https://github.com/ShinMegamiBoson/lookatmyquant) keeps 1,956 experts and scores 85.07% stock vs 82.65% fast on the same suite. Those scores use a different test from Unsloth's.

**Why this distinction matters.** Unsloth lists 20.4 GB of experts for UD-Q4_K_M, leaving about 3.3 GB of other weights. With uniform expert sizes, fetching 8/256 of that pool per step is roughly 638 MB per token before reuse. At 20 tokens/s that requires 12.75 GB/s. Even the [990 PRO's rated sequential peak](https://www.samsung.com/us/memory-storage/nvme-ssd/990-pro-2tb-nvme-pcie-gen-4-mz-v9p2t0b-am/) of 7.45 GB/s would require over 41% of those bytes to be cached. At an illustrative 3 GB/s effective rate the requirement rises to 76.5%. Random reads, routing dependencies and compute consume time too. This is a bandwidth calculation, not a measured SSD speed or a limit for other quantizations.

## Most useful comparison

Start with the current Linux image and a single text session, 4K context, no vision or MTP. Compare IQ1_S, IQ1_M and IQ2_XXS with the same prompts, reasoning level, sampling, token cap and runtime revision. Separate initial load, cold and warm time to first token, prompt processing and sustained generation. Report correct completions per minute alongside tokens/s, repetition, peak memory, swap activity, storage reads per token, board power and throttling.

Then try one draft token at a time on the strongest stable build. Check output agreement and accepted tokens per verification step. Compare a larger expert-streamed model only if the resident options miss important tasks. Start with unmodified routing and use available RAM for frequently requested experts. Profile before investing in custom kernels. A separate boot environment would only be worth pursuing for a demonstrated OS bottleneck or as a systems project in its own right.
