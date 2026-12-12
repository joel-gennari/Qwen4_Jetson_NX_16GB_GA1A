# Qwen4 on Jetson · A private coding assistant for your editor

Connect **Qwen4-35B-A3B** to the coding tools you already use. A single Jetson Orin NX 16 GB runs the model on your local network. Work in your editor on Windows, Linux or macOS, build your own coding agent, or open a chat on your phone or iPad. No Mac or cloud inference service is required.

**45.03 tokens/s sustained coding** · **59.63 tokens/s editing** · **32K everyday context** · **48K optional context**

[Browser and API](chat/LAN.md) · [Setup](SETUP.md) · [Project Chat](chat/README.md) · [Measurements](RESULTS.md) · [Build and recovery](snapshots/2026-12-12-boost/README.md) · [Roadmap](ROADMAP.md)

## Connect your coding tools

Ask your editor to trace a failing test, find the callers of a changed function or propose a patch. Your coding client picks the files to send and controls which edits and commands you approve. The Jetson streams the answer back.

Start the [optional LAN gateway](chat/LAN.md) once per session. Connect any coding client that supports a custom endpoint and one of these APIs.

| Use it from | Connection |
| --- | --- |
| VS Code with Continue, or a custom coding harness | Choose OpenAI Chat Completions. Use `https://<host>:8443/v1`, the API key and model `qwen4`. |
| A terminal agent using OpenAI Responses | Use the same base URL, key and model. See the [Codex provider example](chat/LAN.md#editor-and-terminal-examples). |
| A client using Anthropic Messages | Use `https://<host>:8443` without `/v1`. See the [Claude Code settings](chat/LAN.md#editor-and-terminal-examples). |
| A phone, tablet or desktop browser | Trust the local certificate once, then open the private link. No account or password prompt. Paste code or enable [Project Chat](chat/LAN.md#optional-project-search-and-memory) for a checkout on the host. |

For a single computer, you can also [connect over SSH](SETUP.md#one-computer-over-ssh). The Mac launchers automate this.

**What’s verified?** Local tests covered HTTPS, streaming, browser chat and API routing with a mock model. Full IDE sessions and tool calls still need testing. The speed measurements below used the original Jetson setup. One inference slot serves all clients, so concurrent requests can queue.

## How well does it fix bugs?

A search box sends two requests. The older one finishes last and overwrites the newer result. In a [JavaScript repair test](quality/repairs/tasks.py), Qwen with Full thinking chose the patch that ignored stale completions and kept the last good result when the current request failed. It also solved Python pagination with tied timestamps and C++ time bucketing before the Unix epoch. It missed duplicate webhook deliveries after retries.

| [12 repairs across Python, C++ and JavaScript](quality/repairs/README.md) | Off | Short | Full |
| --- | ---: | ---: | ---: |
| Passed every check | 0 | 3 | **6** |
| Wrong reply format | 10 | 4 | 3 |
| Total time for 12 requests, first pass | 70 s | 182 s | 317 s |

The model chose three edits from supplied alternatives for each problem. Both passes produced the same scores. Ten Off answers missed the three-letter format, so these results tell us little about how well Off writes code from scratch. The automatic selector saved about 30% of the wait but lost two Full solutions.

## What fits in 16 GB

The GPU and CPU share memory. The main model file and its lookup table total **22.35 GB** on disk. The runtime maps the 11.52 GB table from NVMe and reads the rows it needs. That leaves room for a separate draft model and a long conversation on the same board.

The everyday **boost** profile has a 32,768-token window. With **wide**, the model passed all four retrieval and editing checks using **44,006 tokens of synthetic source** in a 49,152-token window. Reading that much code took 165.15 seconds for the first answer. A follow-up that reused the cached prefix took 1.10 seconds. [Context measurements](ROUND7.md)

For many questions, choosing the right files matters more than fitting the whole project. On a 742-file synthetic repository, Project Chat found the three relevant files and returned the first correct answer in **1.94 seconds**, including indexing. Sending all 28K tokens took **87.46 seconds**. The questions used distinctive names, which made those files easier to find. [Search trial](results/2026-12-12/lab-06/search.jsonl)

If you know the symbol, use its exact spelling in your question. When two lines in the selected passage match the same number of terms, search now favors the named declaration. This brought the definition into view in [three synthetic cases](index/README.md#exact-declaration-coverage--2026-12-12) without increasing the 10 KB budget.

## When thinking earns the wait

In a separate [Python test](quality/README.md), Qwen wrote three functions from scratch. One had to resolve simultaneous moves. The first answer checked for a two-step move even though each move could only cover one step. With thinking enabled, it compared the destinations directly and passed all ten movement checks.

| Paired coding test | Thinking off | Thinking on |
| --- | ---: | ---: |
| Generation speed | **45.11 tokens/s** | **37.06 tokens/s** |
| Average time to finish | 16.2 s | 57.2 s |
| Total tokens generated | 1,989 | 6,196 |
| Problems fully solved | 0 of 3 | **3 of 3** |
| Checks passed under the original rules | 10 of 38 | **38 of 38** |
| Checks passed with two extra imports allowed | 19 of 38 | **38 of 38** |
| Additional checks on those same answers, imports allowed | 114 of 360 | **360 of 360** |

Speed includes reasoning tokens. Thinking roughly tripled the number of tokens generated per answer. Each mode produced one answer per problem. The extra checks exercise more inputs on the same six answers.

Start with **Off** for routine edits. Try **Full** for debugging or interacting constraints, then run your project tests. **Short** requests 512 reasoning tokens and **Full** requests 1,536. Preview shows which budget will be used.

**Low · Trial** changes native reasoning effort while keeping Full’s 1,536-token cap. To try it on the Mac, run `QWEN4_EXPERIMENTAL_LOW=1 ./Project-Chat.command` and select Low for your next request. Restart without the variable to hide it.

In a [six-question development comparison](quality/effort/README.md), Low and High both matched all three single-line edits. Low took **6.63 seconds total** against High’s 16.34. On three separate patch choices, Low missed a required reply format and took 33.93 seconds against High’s 31.59. We kept the defaults and reserved [18 unseen edits](quality/edits/README.md) for independent evaluation.

On [six longer edits](quality/edits_more/README.md), Low cut total wait by **about 27%** in both orders, though the median request took longer. Both modes matched five reviewed edits. The sixth needs review.

## How fast is it in everyday use?

The separate [speed suite](results/2026-12-12/lab-07/summary.tsv) used thinking off, one loaded model and one user.

| Workload | T6 tokens/s | T7 tokens/s | What was measured |
| --- | ---: | ---: | --- |
| Sustained coding | 43.69 | **45.03** | 2,808 tokens across three longer requests |
| Short coding | 43.28 | **44.67** | Median of six requests, two reached the output limit |
| Editing | 60.28 | **59.63** | Median of two edits that reuse much of the input |

Including prompt processing and request overhead, sustained coding reached **43.07 tokens/s**. Editing slipped slightly in the latest build. All 11 timing answers matched the previous build, including a known validation bug.

Project Chat now [reports timing by stage](chat/README.md#keeping-it-fast), including token counting and time to first final text. A separate [CPU profile](jetson/tune/SAMPLER.md) found that Full bypassed compact sampling on every call, but sampling used just 0.56 seconds of thread CPU time during 28.21 seconds of generation.

The [latest isolated comparison](jetson/five12/README.md#reuse-result--12-december-2026) reached **51.32 tokens/s** across three longer coding prompts and **46.48** across a second set of three at 918 MHz. It used four draft proposals and reused expert weights. The quota and JSON checks still failed. Live boost retains three proposals and T7.

An [isolated 918 MHz comparison](jetson/round11/TRIAL.md) reached **45.83 tokens/s** with shared expert lookup tables and **46.04** with an additional change to recurrent state updates. The matched T7 control reached **44.97**. The extra change added only 0.45% over shared tables alone. T7 remains the everyday build.

### Orin NX Super and the speed target

Click **Power status** in Project Chat or run `./Qwen4.command --power-status` on the Mac to see the active mode, GPU limits, current temperatures and fan-controller status. Both checks are read-only. The `--boost` inference profile leaves board power settings alone.

The tested Orin NX 16 GB runs **MAXN at a 918 MHz GPU ceiling** on JetPack 6.2.2 and CUDA 12.6. It already uses the fastest GPU setting on this image. A [Super flash](POWER.md) would add 40 W and MAXN_SUPER, both with a 1,173 MHz GPU ceiling. The Super image has no standard MAXN entry. Its 25 W setting drops to 408 MHz. A per-request 25 W to 40 W switch needs verified cooling, automatic recovery and a tested reboot-free round trip first. No Super speeds have been measured here. Peak sampled temperature on the sustained MAXN run was **51.0 °C**.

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

## Where does the project data live?

The Jetson keeps the model and can reuse the beginning of a recent prompt in memory. That cache can disappear when another request takes the slot. Neither chat nor notes train the model.

**Project Chat** builds a [search index](index/README.md) and stores [notes you explicitly save](memory/README.md) under `~/.local/share/qwen4` on the machine running the helper. The Mac launcher keeps both on the Mac. Run the [gateway with a checkout on the Jetson](chat/LAN.md) to keep both there. These files are unencrypted. The browser receives the excerpts and notes it displays.

Try “Why can an old request overwrite a newer result? Show a regression test.” Choose **Preview** to inspect the selection before **Send** calls the model. Use **Save note** for a decision or a verified fix. The helper can suggest code changes but has no file-writing or command tools. Direct API calls bypass this helper and its project memory.

When saving a **Verified fix**, enter a symbol such as `Billing.retry` or a module such as `jobs/queue.py` to require that exact name in future questions. This removed 11 irrelevant recalls on [eight synthetic questions](memory/RECALL.md). Leave the field blank if you may search by symptom alone.

This repository includes source, experiments and measurements. [Setup](SETUP.md) covers the separate runtime build and model weights. A clean installation on a second board is still unverified.

[Privacy and sharing](PRIVACY.md) · [Earlier benchmarks](BENCHMARKS.md) · [Pinned runtime](snapshots/2026-12-12-boost/upstream) · [Rebuild instructions](CODING_RUNBOOK.md)
