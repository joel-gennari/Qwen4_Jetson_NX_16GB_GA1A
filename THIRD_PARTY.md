# Third-party materials

The build scripts and CUDA experiments extend [llama.cpp and ggml](https://github.com/ggml-org/llama.cpp/tree/1f48d0c2dfbd2677bfd728649b71ef49e93afa80). The [upstream MIT notice](LICENSES/llama.cpp.txt) applies to their code, including portions used in patches and probes.

The [layer-loop experiment](quality/loop20/README.md) uses a separately obtained [llama.cpp patch](https://github.com/internet-projects/looped-qwen4/releases/tag/llama-4066b9d-loop5) and [Jason Titus’s v2.2 adapter](https://huggingface.co/sliderforthewin/Looped-Qwen4-35B-A3B). Neither is included here. The [paired analysis](quality/loop20/paired.md) reads third-party grades on demand.

Obtain [Qwen4](https://huggingface.co/Qwen/Qwen4-35B-A3B), [GGUF weights](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/tree/3260a77d6f04ad2a5b227b1915b6a1d148140fad), the [DFlash2 drafter](https://huggingface.co/RadixArk/Qwen4-35B-A3B-Dflash2), NVIDIA software, Caddy and editor clients separately under their respective terms. See the [weight hashes](snapshots/2026-12-12-boost/weights.sha256). This repository contains source and measurement records. It does not bundle the weights, upstream runtime binaries, Caddy or any editor extension.

The experimental workstation model selector also supports separately provisioned [ISTA GSQ-RCO weights](https://huggingface.co/ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF/tree/38e9fe264223145a2c0b52e77d569da0a1161e9f). See the [two expected hashes](jetson/ista96/weights.sha256). Obtain these files separately under their applicable terms.
