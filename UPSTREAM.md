# Qwen4 release and community review · 12 December 2026

This review covers Qwen4-35B-A3B for single-user coding on the Orin NX 16 GB. The external reports below suggest tests for the [roadmap](ROADMAP.md). None establishes a speed gain on this installation.

## Thinking and answer quality

See [improving coding results](quality/IMPROVING.md) for execution feedback, verifiers, training, inference budgets and recent Qwen4 adapter evidence.

- **Native effort and the token cap are separate controls.** Qwen [announced the model on 4 December](https://github.com/QwenLM/Qwen4#news). Its [compatibility template](https://huggingface.co/Qwen/Qwen4-35B-A3B/blob/main/tokenizer-compat/chat_template.jinja#L316) accepts off, low, high and xhigh. Enabled thinking defaults to high. Our [chat requests](chat/server.py) use budget caps and offer explicit native Low as a trial. [Rendered probes](quality/effort/README.md) confirmed distinct Low and Off control tokens on the installed template. The [model card](https://huggingface.co/Qwen/Qwen4-35B-A3B#thinking-control) also allows a direct answer at enabled effort, so record a missing reasoning signal separately from an ignored setting.
- **Low has a measurable tradeoff elsewhere.** A [Reddit report](https://www.reddit.com/r/Qwen_AI/comments/1yhc985/tried_training_qwen4_to_think_less_lowering/) links to [the experiment and data](https://github.com/CarlKho-Minerva/qwen4-short-thinking). On two general knowledge and math test sets, the author reports 21.6% and 22.5% fewer reasoning tokens with low, at mean accuracy costs of 1.1 and 1.3 percentage points. A [second small comparison](https://www.reddit.com/r/Qwen_AI/comments/1yfwgc3/qwen4_35ba3b_tested_at_home_low_effort_beat_high/) favored low on nine everyday tasks repeated twice. Neither answers the local coding question. Test low before considering a fine-tune.
- **Sampling may be confounding the result.** [Qwen's recommended settings](https://huggingface.co/Qwen/Qwen4-35B-A3B#best-practices) differ from the [server defaults](jetson/serve). First isolate presence penalty. Later compare these complete presets, keeping both the model and the task fixed.

| Mode | Temperature | Top p | Top k | Min p | Presence penalty | Repetition penalty |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Thinking | 1.0 | 0.95 | 20 | 0 | 0 | 1.0 |
| Off | 0.7 | 0.80 | 20 | 0 | 1.5 | 1.0 |

## Published coding benchmarks

**Artificial Analysis · 13 December 2026 snapshot.** These figures cover upstream models with tools. They exclude the quantised Jetson build, GA1A Check task, answer reviews and user clarifications. GA1A has no score on either benchmark. See the [local comparison](quality/comparison32/README.md) for the separate Python study.

| Model and reasoning effort | [FrontierCode-AA 2.0](https://artificialanalysis.ai/evaluations/frontiercode-2-0) | [Terminal-Bench 4.1](https://artificialanalysis.ai/evaluations/terminalbench-4-1) |
| --- | ---: | ---: |
| [Qwen4-35B-A3B](https://artificialanalysis.ai/models/qwen4-35b-a3b) · off | 7.4% | 0.5% |
| Qwen4-35B-A3B · low | 16.9% | 11.6% |
| Qwen4-35B-A3B · high (upstream default) | 15.9% | 11.1% |
| Qwen4-35B-A3B · xhigh | 16.1% | 21.2% |
| [Claude Sonnet 5](https://artificialanalysis.ai/models/claude-sonnet-5) · max | 17.6% | 14.6% |
| [Claude Opus 5](https://artificialanalysis.ai/models/claude-opus-5) · max | 31.2% | 49.0% |

FrontierCode uses tests and a weighted rubric to grade 132 tasks in open-source repositories. Terminal-Bench measures how often an agent completes 66 terminal tasks. [Both average three attempts per task](https://artificialanalysis.ai/methodology/intelligence-benchmarking). Compare scores within a column. The ordering changes with the task and reasoning effort.

## Inference and long prompts

- **CPU sampling.** In the [pinned sampling code](https://github.com/ggml-org/llama.cpp/blob/1f48d0c2dfbd2677bfd728649b71ef49e93afa80/common/sampling.cpp#L583-L615), the budget operates on candidates after their creation. The [budget implementation](https://github.com/ggml-org/llama.cpp/blob/1f48d0c2dfbd2677bfd728649b71ef49e93afa80/common/reasoning-budget.cpp#L159-L177) only modifies scores in the forcing state. The [local fast path](jetson/tune/build.py#L38) excludes every budgeted request. This makes profiling the other states worthwhile. The difference in measured thinking speed has multiple possible causes.
- **DFlash2.** The [Unsloth release history](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/commits/main) lists a 7 December MTP update and the 9 December drafter files in revision `3260a77`. Our [recorded weights](QUALITY_AND_SSD.md) already reference that revision. A change to the built-in MTP head does not automatically accelerate the separate Q8 drafter.
- **CUDA and graph scheduling.** A [December 8 RTX 5090 proposal](https://github.com/ggml-org/llama.cpp/issues/34126) combines several changes and reports different greedy outputs. [Mixed attention inputs](jetson/build_mixed.py) are already in use here. Investigate independent changes such as sharing activation conversions. [orinfer](https://github.com/ampliq-dev/orinfer) provides a useful whole-token graph example on SM87, but its Qwen4 setup uses about 28 GB on a 64 GB AGX Orin.
- **Lookup and reuse.** A [December 10 llama.cpp discussion](https://github.com/ggml-org/llama.cpp/discussions/34275) combines DFlash2 and ngram-mod on an RTX 3090 with four slots. Isolate the lookup method on one slot. A [four-GPU Radiance report](https://www.reddit.com/r/LocalLLaMA/comments/1yeky7k/qwen_4_35ba3b_benchmarks_4x_r9700_up_to_1m/) describes reprocessing caused by draft-window reconstruction. Count repeated prompt tokens across several turns here before adding checkpoints. Our [existing checkpoint](jetson/lab/checkpoint.py) already helps changed suffixes.

## What to check on the next release

Review [Qwen releases](https://github.com/QwenLM/Qwen4), [llama.cpp releases](https://github.com/ggml-org/llama.cpp/releases), [DFlash2](https://huggingface.co/RadixArk/Qwen4-35B-A3B-Dflash2) and the GGUF history. Record the exact revision, hardware, quantization, prompt length, concurrency, cache state, reasoning settings and grading method before comparing a new claim. Searches of X and Twitter yielded no directly verifiable matching NX benchmark in this review. Recheck promising posts against original code or measurements.
