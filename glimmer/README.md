# Muse Glimmer 1.5 30B on the Orin NX 16 GB

**First candidate · ISTA-DASLab GSQ-RCO IQ2_S.** Can a dense local model solve difficult multi-file coding tasks that resident ISTA misses, within the same memory and time budgets? Measure correct fixes per hour and time to a verified solution. Consider an optional Glimmer profile only after fresh results show a benefit.

**Current authority · staging only.** Keep [resident ISTA 64K Quick](../ga1a_os/ISTA_RESIDENT.md) online. Preserve the 32K fallback, signed GA1A installation, boost72, workstation defaults and histories. No build, model load, port, service change or trial on the occupied reference board. The next work is offline preparation. A later live trial needs explicit approval for an idle maintenance window.

[Staged files and checks](BASELINE.md) · [Pinned inventory](iq2_s.json) · [Main roadmap](../ROADMAP.md#glimmer) · [Privacy](../PRIVACY.md)

## Magnitude coding results

On 23 December 2026 we reviewed the [OpenEvals local LLM leaderboard](https://huggingface.co/spaces/OpenEvals/local-llm-leaderboard) for Muse Glimmer 1.5 30B. DeepSWE counts tasks that pass hidden tests. All three runs used Pi and llama.cpp with default reasoning and four slots. The [saved leaderboard revision](https://huggingface.co/spaces/OpenEvals/local-llm-leaderboard/blob/9281ede30986d7cf71292164f45debbf12a6d24f/results.json) identifies the hardware and quant provider for each run.

| Quant | File | DeepSWE solved | Pass rate | GPU | Estimated unified memory at 256K |
| --- | ---: | ---: | ---: | --- | ---: |
| Magnitude QAD IQ3_XXS | 11.29 GB | 70/113 | 61.9% | RTX PRO 6000 | 16.4 GB |
| Magnitude QAD IQ2_XXS | 8.63 GB | 60/113 | 53.1% | RTX PRO 6000 | 13.7 GB |
| Unsloth Q8_0 reference | 29.61 GB | 83/113 | 73.5% | H200 | 34.7 GB |

The [memory estimates](https://huggingface.co/spaces/OpenEvals/local-llm-leaderboard/blob/9281ede30986d7cf71292164f45debbf12a6d24f/methodology.html) cover one 262,144-token request. Allow additional headroom for the Jetson OS and services. Neither compact build has a verified fit on our Orin NX. The Q8_0 run used a different GPU and provider, so the comparison cannot isolate the effect of quantisation.

**First Magnitude candidate.** The [11.29 GB IQ3_XXS](https://huggingface.co/magnitudedev/Muse-Glimmer-1.5-30B-GGUF) solved ten more tasks than IQ2_XXS and is about 0.52 GB smaller than the staged ISTA-DASLab Glimmer IQ2_S. Keep that staged file as the control. For a future approved comparison, pin and inspect the Magnitude file separately, test it at 8K under the same settings, then try 16K if the memory checks pass. Reserve IQ2_XXS for a tighter memory budget. These results do not compare either file with resident ISTA Qwen4. No migration is planned.

## Roadmap

| Phase | Work | Evidence needed to advance |
| --- | --- | --- |
| 1. Stage IQ2_S | Keep weights, upstream source archive and verification tools under the private Jetson directory `~/glimmer`. | Both files match the [pins](iq2_s.json), including GGUF metadata and tensor layout. ISTA and gateway remain ready. |
| 2. Prepare offline | Freeze synthetic tasks, request template, scoring, sampling, time limits and failure handling. Test the launcher with a disposable child and simulated occupied lock, lost SSH, memory pressure, timeout and interrupted restoration. | Reject an occupied device without touching the owner. Rehearse cleanup and verify the original profile returns after failures. |
| 3. Install in isolation | During approved downtime, extract verified source to a fresh directory. Build stock llama.cpp for ARM64, CUDA 12.6 and SM87. Use a separate build tree, restricted parallelism and private logs. | Record toolchain, flags, executable hashes and loaded libraries. Confirm Muse Glimmer 1.5, mixed IQ types and Q2_0 support. No system install or Qwen4 overrides. |
| 4. Configure and test | Run the [8K baseline](#first-live-test) before changing any setting. | Successful cold load, expected answers, safe resource use and verified restoration. Record failures too. |
| 5. Compare coding | Run the [matched comparison](#coding-comparison) on both models. | Report unique solves, regressions, verified fixes per hour, time to first token and peak memory. |
| 6. Improve | Change [one variable at a time](#improvement-order). | Confirm the winning configuration on unseen projects before proposing any workstation change. |

## First live test

**Hypothesis.** Stock IQ2_S can serve one short text request and a follow-up at 8K with safe memory headroom. This test establishes feasibility. No throughput claim follows from one run.

**Control.** Start with the pinned GGUF, original BF16 input table and embedded chat template. Use one loopback slot, 8,192 context, batch and microbatch 128, FP16 keys and values, default sliding-window behaviour, full GPU layer offload and memory mapping. Disable automatic fitting so a silent context or offload change cannot pass. Omit vision, draft, custom kernels and GA1A prompt additions. Record actual placement, cache allocation and effective settings.

**Proposed configuration.** Build only the server target with `GGML_CUDA=ON`, `CMAKE_CUDA_ARCHITECTURES=87`, `LLAMA_BUILD_UI=OFF`, `LLAMA_USE_PREBUILT_UI=OFF` and tests and examples disabled. Check the actual binary's help against these [upstream arguments](https://github.com/ggml-org/llama.cpp/blob/cbaade73f34790b5c1df0127cb878bc1bc81e974/common/arg.cpp) before testing. These are proposed options for the guarded launcher, with the private model path and authenticated loopback binding supplied separately.

```text
--offline --no-webui --no-mmproj --parallel 1 --fit off
--ctx-size 8192 --batch-size 128 --ubatch-size 128 --gpu-layers 99
--cache-type-k f16 --cache-type-v f16 --cache-ram 0 --reasoning-effort low
```

Use greedy decoding, seed 1 and 512 total output tokens per smoke request. First ask for just the sum of 17 and 26. The visible answer must equal `43` after trimming whitespace. Keep the conversation and ask to replace 26 with 28 and return only the new sum. Expect `45`. Repeat the second request cold and check the same answer. Record reused input tokens separately. These prompts check transport and history only.

**Procedure.** Check `ga1a doctor`, resident status, sessions, outstanding work, service configuration, profiles, hashes, free SSD, RAM and temperature. Follow the [device procedure](../AGENTS.md#run-jetson-experiments-safely). Never force a busy switch. Only after approval and verified idle state may a supervised handoff release the resident owner. Acquire the existing experiment lock exclusively, verify the isolated port is free and run the [one-second guard](../jetson/tune/monitor.py). Keep recovery on the device even if SSH drops.

**Pass criteria.** Verify template rendering, token counts, end-of-turn handling, a synthetic exact answer and a changed follow-up with a different expected answer. Require no cutoffs, no new swapping, peak temperature below 75 °C and at least 1,300 MiB available throughout. Stop at 75 °C or below 1,200 MiB. Treat a missing sensor, failed lock or unexpected library as a failed run. Record load time, prompt and generation rates separately, plus cold and cached latency.

**Rollback.** On success, cancellation or failure, stop only the trial process group, confirm port release, close its lock and restore the recorded owner when safe. Verify SSH, hashes, profile, resident status, gateway discovery and an authenticated synthetic response. Report any recovery failure before another run. Never delete locks, overwrite a runtime, change boot settings or expose rotated credentials.

## Coding comparison

Use [Round 144](../jetson/ista144/README.md) as historical context. ISTA 64K solved 18/20 short repairs and 3/3 paired repairs. Its generation rates were 34.75 and 29.45 tokens/s respectively. Those tasks are used.

1. Freeze new short functions and two-file repairs with caller regressions, independent hidden checks and fixed timeouts. Keep the same task text and evidence within both input limits. Record rendered counts using each tokenizer.
2. Compare direct first attempts, then the same supervised workflow on each model. Start with 1,024 total output tokens for short tasks and 5,120 for projects. Count reasoning inside those limits. Record actual reasoning settings and any template differences. Keep retries, tools and format failures separate.
3. Grade only reviewed synthetic changes with restricted checks on disposable fixtures. Never execute raw proposals. Include failures and timeouts in costs. Report quality and completion time separately from decoding speed.
4. Alternate at least three matched pairs for timing claims. Hold input, cache state, sampling and limits fixed. Divide summed generated tokens by summed generation seconds. Include prompt, review and verification time in fixes per hour. Report model switching costs separately.
5. Keep ISTA as default. Consider Glimmer for difficult work if it repeatedly solves additional projects within the frozen time limit. Require independent confirmation of a gain in verified fixes per hour before proposing a general switch.

## Improvement order

1. Compare batch sizes against 128 at 8K. Keep the smallest setting with competitive first-token latency and safe RAM.
2. Test the separate Glimmer DFlash-2 Q4_K draft against stock decoding if memory permits. Pin the draft and verify tokenizer compatibility first. Measure acceptance, parity and end-to-end latency. Revert on regressions.
3. If memory limits progress, try a separate Q8_0 input embedding copy against BF16. Measure actual resident memory and rare-token coding accuracy. Keep the output head and original file unchanged.
4. Increase context to 16K and then 32K. Test cold recall, a changed suffix, stale-prefix rejection and sustained editing at each size. Test cache precision separately.
5. After establishing the IQ2_S control, compare [Magnitude IQ3_XXS](#magnitude-coding-results) at the original 8K settings. Investigate CUDA changes only with a measured bottleneck and independent parity tests. No assumed savings from pruning.

Publish only sanitised counts, settings and decisions in the repository. Keep weights, builds, prompt logs, raw replies, credentials and private projects outside Git.
