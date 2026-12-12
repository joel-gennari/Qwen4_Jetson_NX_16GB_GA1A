# What the greedy verifier checks

**A changed answer is evidence of a different decoding path.** On this build we found no shortcut that accepts an unverified DFlash guess on an ordinary greedy request. Greedy agreement with the target in the current batch does not guarantee agreement with a separate run that evaluates one token at a time.

On 13 December 2026 we inspected the Jetson sources at the [pinned revision](../../snapshots/2026-12-12-boost/upstream) with the [r6 router](../../jetson/router/build.py), [compact sampler](../../jetson/tune/compact.hpp) and [per-request extension](../switch24/build.py). Line numbers below refer to the on-device sources before the per-request additions.

1. At temperature zero, `use_spec_rejection()` is false (`router/r6/server-context.cpp`, lines 597–599). The runs do not set synthetic acceptance rates. The ordinary draft path calls `common_sampler_sample_and_accept_n` with the target context and batch indices (lines 4940–4961).
2. In `tune/compact/sampling.cpp`, lines 707–736, the sampler selects the target token, updates the sampler and appends that token. At the first mismatch it stops consuming guesses. If all proposals matched it samples one further target token. The presence penalty is part of the configured sampler. The [compact candidate filter](../../jetson/tune/compact.hpp) runs only under its eligibility checks. A larger accepted fraction measures agreement with the current target pass, not whether the program meets its specification.
3. On a partial acceptance requiring a checkpoint restore, the server replaces the draft with the **already selected** tokens, restores state and copies back the saved sampler (lines 4974–4998). The replay helper at lines 74–95 advances the sampler, reuses those decisions, then samples the next position. A replay is different from a new set of guesses.
4. The [request cap](../switch24/README.md) leaves a loaded draft context in place. Zero prevents proposals. Positive caps can trim lookup as well as DFlash. Compare actual startup depths separately. The route marker alone says which algorithms were enabled. A proposal longer than the DFlash limit establishes that lookup supplied a longer span in this two-algorithm configuration.

The source review establishes the intended comparison. It cannot rule out a runtime bug, altered numerical rounding, ties, or a checkpoint-state discrepancy. The [prompt batching control](../direct25/README.md#separating-the-draft-model-from-the-batch-size) changed an answer with all proposals disabled. To identify a numerical cause at a specific divergence, replay the same prefix under both execution shapes and compare target scores, sampler history and recurrent state immediately before the first differing token. Comparing final answer text alone cannot identify the responsible kernel.

## Recheck the inspected files

Read-only, from the Jetson runtime root. These are source hashes. The [qualified manifest](../../jetson/boost.sha256) and loaded library paths are separate checks.

```sh
sha256sum -c - <<'HASHES'
a380767ff4b3791b4dd7ba1993f0102932ad57017847f80ecc504baefd1ac61a  router/r6/server-context.cpp
1a1a056192fd72defb4d39c9d02dddb4d1b13ad559b7bbbfe47d16d029b5834b  tune/compact/sampling.cpp
dfe72774215ca3a30111af718fcad60dc4665fd49c43e3ca33ffdc61c2cf98d1  llama.cpp/common/speculative.cpp
HASHES
```
