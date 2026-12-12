# Which Qwen4 layers should repeat?

**13 December 2026.** The [direct coding trial](README.md) tests one trained adapter at one position, with thinking disabled. It leaves open whether a different position helps, whether an expert-level approach helps, and whether a model that thinks can reduce its reasoning length enough to pay for extra computation.

## Where the experts live

[Qwen’s architecture description](https://huggingface.co/Qwen/Qwen4-35B-A3B) specifies ten groups of four text layers. Each group contains three Gated DeltaNet layers and one sparse attention layer. Every layer has a mixture-of-experts feed-forward step. Each token uses eight routed experts from a pool of 256 plus a shared expert. Each layer owns its router and experts. Expert 15 in two layers need not have the same role.

The [pinned implementation](https://github.com/ggml-org/llama.cpp/blob/1f48d0c2dfbd2677bfd728649b71ef49e93afa80/src/models/qwen4exp.cpp#L1344-L1390) applies the routed expert projections and a separately gated shared expert. An individual expert is a small feed-forward network. It contains no stack of attention blocks to select by layer number. The loop recomputes attention, routing and expert outputs with the updated token state. The router can select different experts even when their weights are fixed. [Research on trained looped MoEs](https://arxiv.org/abs/2605.09165) observed this effect. We have no expert-selection trace proving it happened on GA1A.

Repeated expert evaluation within a layer is a different design. [Chain-of-Experts](https://arxiv.org/abs/2506.18945) uses separate routers for successive steps. Simply running a deterministic expert twice on identical inputs returns the same result. Feeding its output back changes the input distribution. A learned update, normalization and routing scheme would need validation. There is no evidence here for forcing a particular expert to handle code.

## Why the adapter matters

The installed [experimental GGUF](https://github.com/internet-projects/looped-qwen4/releases/tag/llama-4066b9d-loop5) has SHA-256 `a9388bb7be806a0546b0605c7af93645a4a04b32b22c8593b1c96d9e37136dd0`. Its interval is [12, 28), so the last repeated layer is 27. Inspection of both depth bundles found mixer tensors at 15, 19, 23 and 27. The [source patch](https://raw.githubusercontent.com/internet-projects/looped-qwen4/llama-4066b9d-loop5/llama.cpp/qwen4exp-loop.patch) checks those indices and assigns separate state slots to each pass. Narrowing the interval to 16–23 would fail that check. Expanding it would alter the states seen by the bridges. Preserve the training configuration.

| Adapter | Inclusive indices | Visits at three passes | Available evidence |
| --- | --- | ---: | --- |
| [Titus v2.2](https://huggingface.co/sliderforthewin/Looped-Qwen4-35B-A3B) | 12–27 | 72 | [Published repair comparison](paired.md) averaged 549 → 298 thinking tokens and 161 → 162 solves out of 164. Different runtime, quantization and budget from the Jetson. |
| [halofx](https://huggingface.co/halofx/Qwen4-35B-A3B-Looping-Adapter) | 16–23 | 56 | BF16 pilot gained four and lost three on 60 coding problems, 31 → 32. Median wait rose from 87.1 to 103.2 s. Uses a different mixer and exit gate. No GA1A trial. |

The smaller adapter also changes loop width, bridge parameters and training. Comparing those releases cannot identify the best location. One informative experiment would hold the width at eight, vary only the group-aligned start (12, 16, 20), and train matched bridges or use the same [training-free method](https://arxiv.org/abs/2605.23872) with separate pass state. Keep the single-pass control. Select on development cases, then confirm once on an untouched bank. Measure solves, lost solves, reasoning and final tokens, end-to-end time and RAM. An optional diagnostic is overlap between top-eight expert sets for the same token, layer and different passes. A change in overlap alone earns no quality credit.

First compare one and three passes with **thinking enabled**, matching the same correction prompts, budget and quantization. Count actual thinking tokens separately from final output. A 46% reduction in thinking tokens alone cannot predict speed. At the direct trial's 16.41 versus 9.13 tokens/s, three passes would need roughly 44% fewer **total** tokens just to break even on generation, assuming those rates held. Include prefill, reloads and the deployed drafting path in any practical comparison. A hard cap of 512 may conceal differences in how long the model would naturally think.
