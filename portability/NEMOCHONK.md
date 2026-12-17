# Mistral 5 Nano on Orin NX 16 GB

18 December 2026 · Offline feasibility review

**Keep GA1A and ISTA on the Jetson.** Mistral 5 Nano Preview is a promising coding comparison for a larger host. Neither of the small AtomicChat GGUFs fits in shared RAM. The strongest lead for the full model on this board is to measure expert reuse before attempting SSD streaming. A heavily pruned model would need its own quality evaluation.

## Why it is interesting

[Mistral's model card](https://huggingface.co/mistralai/NemoChonk-Nano-95B-A7B-Preview) reports **95.2B total and 6.7B active**. In the Intelligence Index table, Nano at Max scores 35.7 vs 24.7 for Qwen4 35B A3B at xhigh, including 32.8 vs 21.2 on Terminal-Bench 4.1. The separate coding agent table uses a different harness and has no corresponding Qwen4 score. None of these scores establishes performance for a low-bit conversion on our [repair workload](../quality/ista131/README.md).

Different tokens select different weights. The [configuration](https://huggingface.co/mistralai/NemoChonk-Nano-95B-A7B-Preview/blob/9cd610c3f4de49ebdaed5ca745acee74757713d6/params.json) has 28 routed stages, each selecting 10 of 512 experts alongside a shared expert. Each routed expert has two projections. There are 28 × 512 × 2 × 768 × 4,096 = **90.19B routed weights**. The 72 symbols in the hybrid pattern describe multiple kinds of operations. Counting 72 expert layers would overstate the traffic.

## Measurements from public metadata

The [four official weight files](https://huggingface.co/mistralai/NemoChonk-Nano-95B-A7B-Preview/tree/9cd610c3f4de49ebdaed5ca745acee74757713d6) total 63,290,582,542 bytes (58.94 GiB). For the two smallest variants on [AtomicChat's card](https://huggingface.co/AtomicChat/NemoChonk-Nano-95B-A7B-Preview-GGUF/blob/78e3b19617679600c67594837a3dac3ff9f770b2/README.md), I checked the file sizes and parsed GGUF tensor headers from bounded HTTP ranges. The remaining bytes include the header and all other tensors. These figures describe storage. No full-file checksums, model loading or Jetson benchmark.

| GGUF | File bytes | Total GiB | Routed GiB | Remaining GiB | Routed MB/token without reuse |
| --- | ---: | ---: | ---: | ---: | ---: |
| IQ2_S | 28,788,947,456 | 26.81 | 24.70 | 2.11 | 518.06 |
| IQ2_XXS | 28,946,523,744 | 26.96 | 21.87 | 5.09 | 458.59 |

IQ2_S contains 54 IQ2_XS expert tensors and two IQ3_S down tensors. IQ2_XXS has 54 IQ2_XXS and two Q2_K tensors. The second file has smaller experts but devotes more space to Q8_0 matrices elsewhere. AtomicChat reports a translation failure with IQ2_S even at 640 generated tokens. Its five short checks for IQ2_XXS are too few to establish coding quality.

The [board inventory](../HARDWARE.md#what-is-actually-running) recorded 15.28 GiB total and 12.62 GiB available. Allowing for the [1,200 MiB guard](../AGENTS.md#run-jetson-experiments-safely) left about 11.45 GiB at that point **before** runtime, context and temporary buffers. CPU and GPU share that RAM. Even hypothetical [IQ1_S packing](https://github.com/ggml-org/llama.cpp/blob/56489a569ded577e5420cedb839c47f0b338a17a/ggml/src/ggml-common.h#L418-L431) at 50 bytes per 256 weights takes 16.41 GiB for the routed experts alone. A second 16 GiB machine would leave just 5.19 GiB combined after loading IQ2_S across both, for two operating systems, caches, runtime buffers and safety margin. A distributed split would also add communication latency.

## Could the 990 PRO cover the shortfall?

Assume ordinary single-token decoding, one read of each selected expert, no speculation or batching and all non-routed weights resident. Multiply routed storage by 10/512. With no reuse, IQ2_S would demand **25.90 GB/s** of routed weights at 50 tokens/s. The required fraction of selected bytes already cached is at least 1 − SSD bytes/s ÷ demanded bytes/s.

| At 50 tokens/s | IQ2_S | IQ2_XXS |
| --- | ---: | ---: |
| Minimum hit rate at [7.45 GB/s rated sequential peak](https://www.samsung.com/us/memory-storage/nvme-ssd/990-pro-2tb-nvme-pcie-gen-4-mz-v9p2t0b-am/) | 71.2% | 67.5% |
| Minimum hit rate at an illustrative 3 GB/s | 88.4% | 86.9% |
| Expert pool that fits with a 10 GiB total weight budget | 31.9% | 22.4% |

Capacity fraction and hit rate are different. Strongly clustered requests could hit more often. AtomicChat's calibration touched 14,303 of 14,336 layer-expert pairs, which says little about reuse between adjacent tokens. SSD figures omit random reads, compute and contention. Neither rate was measured here. At 10 tokens/s with 3 GB/s, IQ2_S would need at least 42.1% cached, a more interesting test for a slower specialist.

**First test on a larger host.** Replay public synthetic coding prompts with the unmodified router. Simulate a 10 GiB weight budget using fixed hot experts learned on separate prompts and a recency cache. Measure byte misses per generated token, separately for reasoning and visible output. Retain aggregate counters only. At 3 GB/s, more than 60 MB of misses per token rules out 50 tokens/s under these assumptions. Less than 60 MB warrants testing actual read latency. It cannot prove throughput.

**Smaller derivative.** Keeping 160 experts out of 512 in each IQ2_S stage would project to 2.11 + 24.70 × 160/512 ≈ **9.83 GiB** with other tensors unchanged. This discards 68.75% of experts and changes routing. It is a sizing exercise, with no verified derivative or evidence that coding ability survives. A cache retaining the same number could keep the original routing by fetching misses.

## Runtime compatibility

[Mistral's reference engine](https://github.com/mistral/Mistral5-NemoChonk-Preview#requirements) targets Hopper and Blackwell. The Orin is SM87. The [llama.cpp draft used by AtomicChat](https://github.com/ggml-org/llama.cpp/pull/35028) supports text at up to 2,048 tokens. The separate [follow-up](https://github.com/ggml-org/llama.cpp/pull/35025) adds sparse attention, native three-token prediction, recurrent rollback and a Nano conversion correction. AtomicChat describes its own converter patch. Check conversion and output parity before interpreting speed. Neither pull request demonstrates Orin performance.

The new tokenizer, latent expert dimensions and routing differ from [our Qwen4 target](README.md). Start with an unmodified Nano control on a suitable host. Keep Qwen4's drafter, shortlist and specialised CUDA paths out of that control. Compare on fresh repairs with independent checks and matched total budgets. Preserve the [ISTA speed control](../jetson/ista130/README.md) and the 32K boost72 service.

## Reproduce the storage calculation

From the project root, supply the first 20 MiB of the IQ2_S and IQ2_XXS files in that order. The [pinned file tree](https://huggingface.co/AtomicChat/NemoChonk-Nano-95B-A7B-Preview-GGUF/tree/78e3b19617679600c67594837a3dac3ff9f770b2) lists each file in a directory with the same stem. Use a bounded range of bytes 0–20971519 outside Git. The prefix includes a small amount of tensor data after the header. The [block definitions](https://github.com/ggml-org/llama.cpp/blob/56489a569ded577e5420cedb839c47f0b338a17a/ggml/src/ggml-common.h) give storage per 256 parameters. Tensor offsets independently gave the same totals.

```sh
python3 -B - "$iq2_s" "$iq2_xxs" <<'PY'
from math import prod
import sys
from portability.inventory import inspect_layout

block = {17: 74, 21: 110, 16: 66, 10: 84}
for path, size in zip(sys.argv[1:], (28788947456, 28946523744), strict=True):
    meta, tensors = inspect_layout(path)
    pairs = [(shape, kind) for name, (shape, kind) in tensors.items() if "_exps." in name]
    assert meta["architecture"] == "nemochonk" and meta["experts_used"] == 10
    assert len(pairs) == 56 and all(shape[2:] == [512, 1] for shape, _ in pairs)
    routed = sum(prod(shape) // 256 * block[kind] for shape, kind in pairs)
    remaining = size - routed
    cold = routed * 10 / 512
    print(size, routed / 2**30, remaining / 2**30, cold / 1e6)
    print("Hit fractions", [1 - rate * 1e9 / (50 * cold) for rate in (7.45, 3)])
    print("Cache capacity fraction", (10 * 2**30 - remaining) / routed)
    print("160 experts per stage, GiB", (remaining + routed * 160 / 512) / 2**30)
PY
```
