# Qwen4 on Jetson Orin NX 16 GB

Run **Qwen4-35B-A3B** as a private coding assistant on a single Jetson. Your Mac searches the repository and remembers decisions you approve. You can inspect the selected code before sending it over SSH. The Jetson streams the answer back without a cloud inference service.

**45.03 tokens/s sustained coding** · **59.63 tokens/s editing** · **32K everyday context** · **48K optional context**

[Get started](SETUP.md) · [Project Chat](chat/README.md) · [Measurements](RESULTS.md) · [Build and recovery](snapshots/2026-12-12-boost/README.md) · [Roadmap](ROADMAP.md)

## What fits in 16 GB

The GPU and CPU share memory. The main model file and its lookup table total **22.35 GB** on disk. The runtime maps the 11.52 GB table from NVMe and reads the rows it needs. That leaves room for a separate draft model and a long conversation on the same board.

The everyday **boost** profile has a 32,768-token window. With **wide**, the model passed all four retrieval and editing checks using **44,006 tokens of synthetic source** in a 49,152-token window. Reading that much code took 165.15 seconds for the first answer. A follow-up that reused the cached prefix took 1.10 seconds. [Context measurements](ROUND7.md)

For many questions, choosing the right files matters more than fitting the whole project. On a 742-file synthetic repository, Project Chat found the three relevant files and returned the first correct answer in **1.94 seconds**, including indexing. Sending all 28K tokens took **87.46 seconds**. The questions used distinctive names, which made those files easier to find. [Search trial](results/2026-12-12/lab-06/search.jsonl)

## When thinking earns the wait

An inventory system needs to reject an order without changing stock if even one item is unavailable. With thinking off, Qwen deducted stock before it knew whether the order could be filled. With thinking on, it checked every item first. The difference showed up in the tests.

| Paired coding test | Thinking off | Thinking on |
| --- | ---: | ---: |
| Generation speed | **45.11 tokens/s** | **37.06 tokens/s** |
| Average time to finish | 16.2 s | 57.2 s |
| Total tokens generated | 1,989 | 6,196 |
| Problems fully solved | 0 of 3 | **3 of 3** |
| Checks passed under the original rules | 10 of 38 | **38 of 38** |
| Checks passed with two extra imports allowed | 19 of 38 | **38 of 38** |
| Additional checks on those same answers, imports allowed | 114 of 360 | **360 of 360** |

Speed includes reasoning tokens. Thinking roughly tripled the number of tokens generated per answer. The [paired measurements](quality/README.md) cover stock reservations, pathfinding and simultaneous movement. Each mode produced one answer per problem. The extra checks exercise more inputs on the same six answers.

Start with **Off** for routine edits. Try **Full** for debugging or interacting constraints, then run your project tests. **Short** requests 512 reasoning tokens and **Full** requests 1,536. Preview shows which budget will be used.

In a separate [12-task repair test](quality/repairs/README.md) across Python, C++ and JavaScript, Full solved six, Short three and Off zero in both passes. Ten Off replies missed the required three-letter format. The experimental automatic selector saved about 30% of the wait but lost two Full solutions, so the choice stays manual by default.

## How fast is it in everyday use?

The separate [speed suite](results/2026-12-12/lab-07/summary.tsv) used thinking off, one loaded model and one user.

| Workload | T6 tokens/s | T7 tokens/s | What was measured |
| --- | ---: | ---: | --- |
| Sustained coding | 43.69 | **45.03** | 2,808 tokens across three longer requests |
| Short coding | 43.28 | **44.67** | Median of six requests, two reached the output limit |
| Editing | 60.28 | **59.63** | Median of two edits that reuse much of the input |

Including prompt processing and request overhead, sustained coding reached **43.07 tokens/s**. Editing slipped slightly in the latest build. All 11 timing answers matched the previous build, including a known order-ID mistake.

### Orin NX Super and the speed target

The tested Orin NX 16 GB ran **MAXN at a 918 MHz GPU ceiling** on JetPack 6.2.2 and CUDA 12.6. The **MAXN_SUPER** configuration would require a different flash image. Its 1,173 MHz GPU ceiling remains untested here. These results came from software changes with the existing clocks, power settings and Linux installation. The highest one-second temperature sample in the sustained live run was **51.0 °C**.

We haven't established the board's maximum speed. **50 sustained coding tokens/s** is the next target, with correct answers, responsive edits and enough free memory to keep serving. [Hardware](HARDWARE.md) · [Power modes and recovery](POWER.md)

## What made the difference

| Change | Why it helps |
| --- | --- |
| [Model and storage](QUALITY_AND_SSD.md) | IQ1_M weights and the memory-mapped IQ4_NL lookup table balance model quality and memory use. The weights stay unchanged as you work. |
| [Speculative decoding](CODING_RUNBOOK.md) | A small Q8 DFlash2 model proposes three tokens at a time. Its shortlist lowers drafting cost while the main model verifies each proposal against its full vocabulary. In an [early short-code test](results/2026-12-12/summary.tsv), Q8 drafting raised generation from 15.88 to 32.70 tokens/s. |
| [Edit routing](jetson/router/ROUTING.md) | On edits, an eight-token match can propose up to 48 tokens of unchanged source for verification. New code uses the ordinary draft path. |
| [CUDA kernels](dot-experiment/round7/README.md) | Specialized kernels reduce memory traffic and unpack low-bit weights on the Orin GPU. Three kernels ran 9.4–13.9% faster. All 958,464 output comparisons across candidate variants matched. |
| [CPU sampling](jetson/tune/compact.hpp) | A compact greedy sampler reduces CPU work between GPU steps. The [combined kernel and sampler update](results/2026-12-12/tune-04/summary.tsv) raised the earlier short-code median from 34.98 to 40.80 tokens/s. |
| [Batching and caching](results/2026-12-12/lab-06/t6/long.jsonl) | A larger prompt batch and a checkpoint near the end of long inputs brought the 28K first answer from 103.75 to 87.46 seconds. Changing just the question took 1.32 seconds. |
| [Local search](index/README.md) and [memory](memory/README.md) | An incremental index refreshes changed files. Exact matches take priority. Approved decisions and fixes carry into later chats for that checkout, even after the model cache is gone. |

We kept fixed-depth drafting after an [adaptive version](jetson/round7/README.md) slowed down and changed two answers. The [lab journal](JOURNAL.md) records unsuccessful trials alongside the improvements.

## Try it on an installed system

You need a Mac, a matching Jetson runtime and a key-based SSH alias named `jetson`. This repository includes source, experiments and measurements. Obtain model weights and build the runtime separately using [Setup](SETUP.md). A clean installation on a second board is still unverified.

1. Open [Project-Chat.command](Project-Chat.command) and choose a Git checkout. Use [Qwen4.command](Qwen4.command) for plain chat without project access.
2. Ask a question such as “Where does the order ID get validated?” Choose **Preview** to check excerpts and recalled notes locally.
3. Choose **Send** to share the selected context and conversation with your Jetson. Project Chat can suggest changes to code. It has no file-writing or command tools.
4. Save a decision or a fix you have verified with **Save note**. Start a new chat to reuse approved notes. The local store is unencrypted.

The OpenAI-compatible endpoint is `http://127.0.0.1:8094/v1` through the SSH tunnel, with model ID `qwen4`. Keep it on loopback. Closing the browser leaves the server available. Run `./Qwen4.command stop` to stop it and close the tunnel.

[Privacy and sharing](PRIVACY.md) · [Earlier benchmarks](BENCHMARKS.md) · [Pinned runtime](snapshots/2026-12-12-boost/upstream) · [Rebuild instructions](CODING_RUNBOOK.md)
