# Qwen4 deployment check · 2026-12-12

This is a standalone inference installation on the Orin NX. The user requested the fastest practical Qwen4 setup. The check uses public weights with no learning or editing. Use Linux and the existing power configuration. Keep the HTTP listener on loopback.

Before collecting results, I expect the shared on-demand n-gram table to let IQ1_S and IQ1_M run without sustained swapping. I expect one-token MTP to improve median decode speed on the longer prompts. IQ2_XXS may run out of shared memory. These are engineering expectations, not a quality benchmark.

Start with CUDA SM87, one slot, 4,096 context, thinking disabled, 512 batch, 128 microbatch and flash attention. Compare plain generation with one-token MTP on the same main weights. Try two drafts and a larger context where headroom permits. Compare all three sizes on matching settings where possible. Stop a configuration if it causes severe memory pressure or fails to load. Record the actual flags and any changes.

Run the fixed math, fact and JSON prompts, plus prose and code, twice at temperature zero. Check the first three with exact answers and inspect both longer answers for instruction following, repetition and truncation. Do not execute generated code. Prioritise a correct usable answer and then median generated tokens/s across the four longer answers. Break close calls using response latency, memory headroom and precision. Compare server timing with wall time, including first visible content. Watch power, swap, temperature and memory. The same prompts on the same device are repeated measurements, not independent quality tests.

Keep model hashes, source revision, server logs, response JSONL with timings, launch flags and telemetry under the isolated Jetson installation. Retain compact results locally. No boot changes or startup service.
