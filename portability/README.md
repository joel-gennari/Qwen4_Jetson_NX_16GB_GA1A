# Carrying the Orin work to another model

**The measurements, test suite and source changes travel well. Speed depends on the new checkpoint, tensor formats and runtime.** A fine-tune that keeps the architecture, token IDs and quantization layout is the best prospect for reuse. Even then, changes to draft acceptance can change tokens per second. A new model deserves a separate intelligence assessment.

## Model-independent workflows

[Recheck GA1A after an upgrade](HARNESSES.md). Separate model settings from routing, planning, verification, tools and scoring. Compare the change in each workflow’s benefit against both models’ own direct answers.

## What to keep and what to check

| Component | Decision for the next release |
| --- | --- |
| Mac launcher, SSH tunnel, monitoring, benchmark prompts | Reuse the workflow. Stage new files in a separate directory and preserve the [recovery snapshot](../snapshots/2026-12-12-auto/README.md). |
| [Automatic routing](../jetson/router/ROUTING.md) | Reuse the intent rules. Check server request parsing, rendered chat template, stop IDs and edit lookup. Repeat multi-turn tests. |
| [T4 CUDA kernels](../dot-experiment/iq2/FUSED.md) | Check the *actual tensors*. The down path uses eight routes, 32-lane warps and 512 → 2048 IQ2_XXS, IQ2_XS or IQ2_S non-fused projections. The other path accelerates fused IQ2_XXS. Verify dispatch with a trace. A new quant can bypass either path even with the same model name. |
| [T5 projection](../dot-experiment/next/README.md) | Check the K=2048 constant Q4_K matrices, row counts, column dispatch, packing, CUDA architecture and the original T4 object. Rebuild the private library and rerun numerical checks. |
| [T6 down projection](../dot-experiment/round6/README.md) | Check both IQ2 formats, the sign encoding and the T5 dispatcher. Re-run the device parity and timing gates. Keep the original arithmetic on any unqualified shape. |
| [Large batches and checkpoints](../jetson/lab/checkpoint.py) | Recheck 32K capacity, activation memory, positional state and prefix reuse. Time initial, changed-tail and continuation requests separately. A different cache implementation may need no patch. |
| [Project Chat](../chat/README.md) | Reuse Mac search and explicit notes. Verify the new tokenizer endpoint, template overhead, context reserve, streaming format, routing and the synthetic inventory answers before switching. |
| [T7 packed selectors](../dot-experiment/round7/README.md) | Confirm the sign maps, expert packing, supported shapes and architecture. Repeat the CPU sign checks, GPU reference comparisons and full request comparisons before enabling. Check whether the long coding suite still reaches the same generation speed. |
| [Coding quality](../quality/README.md) | Re-test the template with reasoning omitted, explicitly disabled and enabled. Check that generation actually separates reasoning. Compare final code on held-out inputs at a declared token budget. |
| [Compact sampler](../jetson/tune/compact.hpp) | Check token IDs, suppression, penalties, tie order and upstream sorting. Current guards include greedy sampling, at least 65,536 tokens and top-k 1–128. Keep the dense fallback for unsupported requests, including grammar. |
| [PLE file](../snapshots/2026-12-12-auto/weights.sha256) | Require a release-matched table and verify all shard hashes. The current IQ4_NL table is shard 1 of 2, with zero-based indices. A matching shape or file name alone cannot establish the right contents. |
| [DFlash2](../jetson/build_mixed.py) and [shortlist](../jetson/build_coding.py) | Verify the draft was built for the new target, layer taps and mixed attention input. Retest depth and draft acceptance. The 65,536-row shortcut is for the selector only and depends on direct IDs, the packed lattice and a full target verifier. Start with the target alone if compatibility is uncertain. |
| Shared libraries | Rebuild the overrides against the selected llama.cpp revision and the actual Jetson compiler, CUDA toolkit and SM87 flags. Verify loaded files and hashes. Matching source commits alone cannot establish binary compatibility. |

## Inspect a candidate

[baseline.json](baseline.json) records the active GGUF headers captured on the Orin on 2026-12-12. It covers the [three snapshot files](../snapshots/2026-12-12-auto/weights.sha256) and the pinned llama.cpp revision. From the checkout root, with local candidate files and a matching source checkout, run the following. Omit optional PLE or draft arguments when unavailable.

```sh
python3 portability/inventory.py \
  --target /path/to/target.gguf --ple /path/to/ple.gguf --draft /path/to/draft.gguf \
  --revision "$(git -C /path/to/llama.cpp rev-parse HEAD)" \
  --compare portability/baseline.json > candidate.json
python3 -B -m unittest discover -s portability -v
```

The standard-library reader accepts little-endian GGUF v3 and fingerprints metadata, token order, templates and tensor names, shapes and type IDs. Unlabelled types retain their numeric IDs. It reads headers only by default. Add `--hash-weights` to hash entire files and compare against trusted release digests separately. The baseline omits full-file hashes in its JSON, so enabling that option also produces digest-field differences. Exit zero means the report was generated. Every report says `REQUALIFY`, including one with no differences. The tool cannot validate payloads, draft training, actual runtime overrides or effective context.

The baseline has 40 IQ2 down tensors and 32 pairs of IQ2_XXS gate and up tensors. There are 41 stored blocks and [40 active target layers](../results/2026-12-12/coding-02/cache8k/allocations.txt) in the original serving configuration. The target and draft share 248,320 token IDs in identical order. Their full tokenizer and template fingerprints differ. Compare each role against its own prior version. The header's 1,048,576-token context is a model setting. Memory, prompt latency and retrieval quality determine practical limits.

## Requalification checklist

1. Verify release provenance and file hashes. Save a new manifest, compiler settings and effective server options. Confirm the clean target works before enabling private libraries.
2. Measure the new release's own unmodified control at each tested context. Check answer quality on fresh tasks separately from speed. Different releases are expected to produce different text.
3. Reapply one optimization at a time. Require zero numerical mismatches on the selected device probes and ordered top-k fixtures. For each exact optimization compare against the same new model and fixed decoding settings. Investigate every divergent answer before promotion.
4. Repeat the [eight mixed tasks](../jetson/check_routes.py) twice, require all eight intended routes, matching greedy control answers and two correct edit syntax trees. Check seven [follow-ups](../jetson/check_turns.py), both [API probes](../check_api.py), completion counts and retrieval from early, middle and late positions at the intended window. No extra cutoffs or regressions. Compare prompt time, decode speed and end-to-end time separately.
5. Maintain the [temperature and memory limits](../TUNING_PLAN.md). Promote only repeatable improvements. Keep each build and its own fallback isolated until the live route and rollback have been verified.
