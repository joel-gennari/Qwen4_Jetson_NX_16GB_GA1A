# HorizonKV for Jetson Qwen4 and ISTA

This experimental llama.cpp build pages selected attention rows through temporary files. It targets Qwen4-35B-A3B IQ1_M and the ISTA IQ2_S quantisation. Neither installed model, launch script, router nor service needs changing. Only synthetic CPU runs have been attempted. Keep the resident owner and signed fallback intact.

## Approach

The reference headers agree on 16 query heads, two KV heads, width 256, four indexer heads of width 128, a top budget of 2,048 and a trained context of 1,048,576. Both use the Qwen4 experimental graph. See the [original allocation evidence](../QUALITY_AND_SSD.md#actual-cache-footprint-and-mflashkv-decision) and [64K screen](../jetson/ista143/README.md).

The design follows [Ash Hart's HKV v0.2.0 Qwen4 implementation](https://github.com/ashhart/HKV/blob/29b30469a6405ccbc18466fe9efe968bd89a033c/palimpsest/mlx_x0/qwen4_hkv.py). This is an independent C++ implementation of its four-token int8 KV layout. No MLX or upstream Python code is needed. The [pinned llama.cpp graph](https://github.com/ggml-org/llama.cpp/blob/1f48d0c2dfbd2677bfd728649b71ef49e93afa80/src/models/qwen4exp.cpp) retains its own indexer, RoPE, recurrent state, gate, output projection and Flash Attention.

1. [prepare.py](prepare.py) checks three file hashes and writes a new source tree. With the environment variable unset the stock graph remains available in the same build. In the experiment the target K and V tensors each have one placeholder cell. Logical cells and the FP16 indexer keep their original sizes.
2. [hkv.h](hkv.h) receives post-RoPE keys, values, append positions and llama.cpp's exact per-query list of selected cells, including the incomplete tail. Each layer stores 512 recent tokens in FP16. Each completed four-token block also goes to an unlinked file as 4,096 signed bytes and 16 FP16 scales, one per K/V head and token.
3. A bounded least-recently-used cache holds 512 cold blocks per layer. The CPU stages only selected rows into compact FP16 K and V views with a padding mask. Each query gets its own slice, including during prefill. The indexer runs every step. There is no stale selection interval.
4. Only one fresh sequence with contiguous positions, FP16 cache parameters, Flash Attention and microbatches of 1–8 is supported. Use a fresh process for each run. No chat server, drafting, checkpoint restore, shifting, branching, slot reuse or saved sessions. Unsupported operations and I/O errors can terminate the experimental process. Do not link it into a serving system.

### Capacity limits

At 65,536 slots, ten full layers require 320 MiB for the stock FP16 indexer alone. The recent and cold row payloads together add up to about 30.2 MiB across those layers. One staging tensor takes up to 4.51 MiB per query or 36.04 MiB at eight queries. Graph scheduling, additional buffers, allocator overhead, weights, recurrent state and OS file cache are extra. These figures are payload calculations. There is no measured Jetson RAM saving yet. The original 64K Q8 target plus indexer used 850 MiB.

The temporary files grow by 10,320 bytes per token across ten layers, about 645 MiB at 64K. A completely cold 2,048-token selection can require 512 block reads per layer, about 20.2 MiB across ten layers per generated token. Linux cache eviction advice is best effort. Dirty pages can remain in shared memory. This port provides neither direct device I/O nor a constant total memory guarantee. The retained FP16 index alone would cost 5 GiB at 1M.

## Reproduce offline on the workstation

Use a clean, trusted [llama.cpp source archive](https://github.com/ggml-org/llama.cpp/archive/1f48d0c2dfbd2677bfd728649b71ef49e93afa80.tar.gz) unpacked outside any runtime. Set LLAMA_SOURCE to its extracted root. Use a local private temporary directory with space for a separate build. The checker sets GA1A_HKV_DIR only for candidate children. It uses generated tensors and no weights, prompts or network.

```sh
work=$(mktemp -d)
python3 -B horizonkv/prepare.py "$LLAMA_SOURCE" "$work/src"
cmake -S "$work/src" -B "$work/build" -DCMAKE_BUILD_TYPE=Release \
  -DGGML_METAL=OFF -DGGML_CUDA=OFF -DLLAMA_BUILD_TESTS=OFF \
  -DLLAMA_BUILD_TOOLS=OFF -DLLAMA_BUILD_EXAMPLES=OFF -DLLAMA_BUILD_SERVER=OFF
cmake --build "$work/build" --target llama -j 4
python3 -B -m unittest discover -s horizonkv
python3 -B horizonkv/check.py "$work/src" "$work/build"
python3 -B horizonkv/check.py "$work/src" "$work/build" --long
```

The build is disposable. Remove only the private work directory after use. Files are unlinked on creation and closed on reset or exit. Unlinking does not securely erase storage. Use synthetic data only.

## Experiments on 27 December 2026

Hypothesis — selected rows can be staged without a full resident attention allocation. Compare against direct FP32 attention on identical synthetic rows, then against the same llama.cpp build with ordinary resident FP16 cache. Reject invalid reads, require less than 1% relative L2 error and below 0.01 maximum absolute error on the tensor checks. The graph regression gates of 1% relative L2 and 98% matching top logits were set after the initial short development screen. Roll back by exiting the isolated process. No defaults change.

- [Tensor checks](test.cpp) use all 16 query heads and compare against independently recomputed softmax. Empty history, an eight-query batch after 1,024 tokens and a 65,536-token prefix with 2,048 selected rows plus the current token passed. The last case measured relative L2 error 0.003960 and maximum absolute error 0.000194. The first gather read 512 cold blocks. A repeat added zero reads. Truncation, missing rows, gaps, empty selection, invalid values and reset checks passed.
- [Graph fixture](smoke.cpp) uses a tiny, generated two-layer Qwen4 model with one recurrent and one QSA layer, 4,096 slots, a 256-entry vocabulary and seed 27. Compare the last logit vector of each batch, including single-token decode. This exercises the real llama.cpp scheduler and graph. It cannot measure coding quality. The first all-int8 implementation matched 66/67 top choices. Keeping recent rows at FP16 and caching selected blocks restored 67/67 on the same fixture. The 1,024-token test fell from 19 to 16 file reads.
- The first one-layer fixture lacked recurrent state. The hybrid graph also needed its value indices allocated even when the pager consumes key indices only. The indexer constructor uses the MLA flag, so it must be excluded separately. The [checker](check.py) verifies that the 8 MiB target allocation falls below log precision while the 2 MiB indexer remains. A first long control hit RMS normalisation failure with an invalid positive recurrent coefficient. The corrected fixture fixes the decay at −0.5 for both arms.
- Corrected CPU comparison on Apple ARM64 with the patched library and optimised GGML kernels. At 529 tokens, all 67 last-token choices matched and relative logit L2 was 0.00006684. At 2,057 tokens, all 258 matched and relative L2 was 0.00086320. Only the last few batches exceed the selection budget. These are development checks, not independent model benchmarks.

## Jetson gate

A read-only preflight found one NVMe device mounted as the system disk, ISTA 64K online and roughly 1.45 GiB available. Follow the [storage decision](../ROADMAP.md#discussion-required) and [device procedure](../AGENTS.md#run-jetson-experiments-safely). No streaming on the system disk or owner interruption is authorised. Never run this build in the resident tree. A RAM-backed synthetic exercise tests graph placement only and cannot qualify SSD performance.

In an approved isolated window, use a fresh build with GGML_CUDA enabled and CMAKE_CUDA_ARCHITECTURES=87. Use the one-second guard and an approved private temporary filesystem for TMPDIR. The checker accepts --cuda to request CUDA0 with all synthetic layers offloaded and reject missing CUDA compute buffers. Staging remains a CPU custom op. Check placement and transfers explicitly. The default checker uses CPU. Keep the stock comparison and candidate on the same backend. Stop on any mismatch, unexpected fallback, allocation failure, thermal or RAM guard event. Verify the original owner and gateway after the test.

Before real models, check native block selection, total shared memory including page cache, cold page latency, repeat reads and prefill on the approved storage. Test the IQ1_M and IQ2_S models separately with one sequence and no drafter. Compare stock FP16 first, then the installed Q8 memory budget and fresh repair quality. Require measured capacity need, safe headroom and three alternating pairs before making speed claims. A tiny microbatch and synchronous reads may be too slow even if the memory fits.
