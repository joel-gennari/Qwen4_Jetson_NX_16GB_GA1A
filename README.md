# Qwen4 on Jetson Orin NX 16 GB

A single-user coding assistant with a Mac client and a Linux Jetson backend. The 2026-12-12 snapshot generated **45.03 tokens/s** across three longer coding tasks, or 43.07 including request time. Start with 32K context. Use 48K for long inputs and enable Think when correctness matters more than latency.

| Start here | Contents |
| --- | --- |
| [Setup and local projects](SETUP.md) | Mac launchers, private checkout registry and repeatable workload sizing |
| [Working snapshot](snapshots/2026-12-12-boost/README.md) | Release files, evidence inventory, deployed runtime and rollback |
| [Measurements](RESULTS.md) | What passed, what regressed and where the raw measurements live |
| [Roadmap](ROADMAP.md) | Next experiments and criteria for keeping changes |
| [Privacy and release checks](PRIVACY.md) | What stays outside Git and how to inspect a release |
| [Lab journal](JOURNAL.md) | Chronological work, including rejected experiments |

This is a hardware-specific research checkout. Model weights, compiled libraries and local projects are supplied separately. The launchers expect an installed server.

## Open chat

Double-click [Qwen4.command](Qwen4.command) on the Mac, or run `./Qwen4.command` from the checkout. It starts the Jetson server if needed, checks its health, creates or reuses the SSH tunnel and opens [local chat](http://127.0.0.1:8094/). Use `./Qwen4.command stop` to close both. Use `ssh jetson '~/qwen4/qwen4 status'` to see the selected settings and sleep state. The OpenAI-compatible base URL through the tunnel is `http://127.0.0.1:8094/v1` with model `qwen4`.

The [installed profile](jetson/profile) selects IQ1_M, the Q8_0 DFlash2 draft at depth 3, 32,768 tokens of context, a 1,024-token physical batch and 512-node CUDA graph chunks. This is a single-user text configuration with thinking off and temperature zero by default. Clients can override sampling. No vision projector is installed. Stop the server before changing the profile. See [rebuild and rollback](CODING_RUNBOOK.md) for the original 8K profile. A simpler fallback is `IQ1_M 2 4096 512` using built-in MTP and the original library.

## Boost, wide and optional thinking · 2026-12-12

Open [Project Chat](Project-Chat.command) for automatic source selection and saved project notes. Tick **Think** to spend more generation time on a difficult request. The [paired code trials](quality/README.md) found that all three thinking answers passed, compared with zero complete solutions when off. With the two unrequested imports supplied in a secondary check, the case count rose from 19/38 to 38/38. Time rose from about 16 to 57 seconds per answer. These are three synthetic tasks. Ordinary chat runs with thinking off unless explicitly overridden.

The [T7 GPU kernels](dot-experiment/round7/README.md) keep the existing model, Q8 draft and depth three. The [isolated trial](results/2026-12-12/lab-07/summary.tsv) reached 45.10 tokens/s pooled on three longer code completions, up from 43.69. The live repeat produced **45.03 tokens/s** on the same 2,808 generated tokens, or 43.07 including prompt time. Individual tasks ranged from 44.59 to 45.88. Short coding reached a 44.67 median and edits 59.63, slightly below the previous 60.28 for edits. All 11 timing-suite answers were unchanged, including the known mistakes. Edit and short-code rates describe separate workloads. The [adaptive draft experiment](jetson/round7/README.md) was slower and changed two answers, so it stays disabled.

The **boost** profile keeps the 32K window and batch of 1,024. Select **wide** for 49,152 tokens and a smaller physical batch. A [44,006-token synthetic source](results/2026-12-12/lab-07/wide48/long.jsonl) yielded its first correct answer in 165.15 seconds and a cached continuation in 1.10 seconds. See the [round notes](ROUND7.md) for limits and rollback.

## Automatic search and project memory · 2026-12-12

Double-click [Project-Chat.command](Project-Chat.command), select a Git checkout and ask a question. **Preview** searches locally. **Send** shares selected excerpts, the conversation and recalled notes with your Jetson. **Save note** keeps a decision for the next conversation. Suggestions are drawn from your latest message and require explicit approval. The index refreshes on each lookup. Automatic related-word search is limited to missing keyword matches after a [fresh test](chat/UNSEEN.md) found a regression. Choose Related words to broaden an existing match. Ordinary chat remains separate. Read the [guide](chat/README.md) for privacy, source selection, context limits and deleting notes.

On a [742-file synthetic inventory project](results/2026-12-12/lab-06/search.jsonl), focused search selected three files and returned the first correct answer in 1.94 s, including indexing. The complete input took 87.46 s. All three focused queries were correct. Those questions used distinctive names, so check the selection on broader requests.

The [incremental index](index/README.md) covered 2,290 inventory files, 644 in the first game and its engine, and 365 in the second game. Initial searches took 1.06–6.84 s on this Mac. The immediate repeats took 0.039–0.148 s. Only eligible Git-tracked working files are indexed. The [memory store](memory/README.md) holds explicit notes in plain text. Neither project code nor notes belong in these result directories.

## Earlier fast 32K profile · 2026-12-12

**Live medians on the short suite reached 43.28 tokens/s writing code and 60.28 editing it.** The earlier project profile measured 42.04 and 59.32. Six new-code requests took 51.35 seconds overall. Two hit the 512-token limit. Both edits matched their reference syntax trees. All eight answers were unchanged. A request with shared text can be much faster than writing new code. See the [comparison](results/2026-12-12/lab-06/summary.tsv), [pooled speeds](results/2026-12-12/lab-06/pooled.tsv) and [journal](JOURNAL.md).

On three [longer coding tasks](results/2026-12-12/lab-06/live/sustained.jsonl) generation averaged **43.69 tokens/s** across 2,808 tokens, or 41.85 including the requests and prompt processing. The 45–50 goal remains open. All three parsed, but the inventory answer confused SKU and order ID. In a [follow-up](results/2026-12-12/lab-06/stock-note.jsonl) the recalled project rule accompanied a correct choice of field. This single retry is outside the timing suite. Always check generated code against project tests.

The [new CUDA kernel](dot-experiment/round6/README.md) changes two IQ2 down projections. The [checkpoint change](jetson/lab/checkpoint.py) keeps a point near the end of long inputs while the larger batch accelerates prompt processing. No weights, power settings or system libraries changed. The [28,009-token inventory trial](results/2026-12-12/lab-06/t6/long.jsonl) took **87.46 s** for the first answer, **1.08 s** to continue, **1.32 s** for a different question on the same files and **2.59 s** for a small edit. The model was loaded before the first request. These are single measurements on synthetic source.

## Earlier project profile · 2026-12-12

**Earlier default · 32,768 tokens of context, 42.04 tokens/s for new code and 59.32 for edits.** On the short fixed suite, six new-code requests took 52.90 s total and two edits took 12.54 s. Both edit syntax trees matched and all eight responses reproduced the earlier 8K answers, including two cutoffs at the benchmark limit. The live medians describe these tasks only.

Double-click [Project-Context.command](Project-Context.command) on the Mac to select files locally. Choose the Git project, enter filename keywords and a question, and review the selection. A private text copy is optional. Check the contents before pasting into a fresh Qwen4 chat. No automatic uploads or project changes. The [local tool and sizing survey](project_context/README.md) explain the filters, budgets and limitations. Reserve at least 4,096 tokens for framing, history and output.

The [32K test](results/2026-12-12/context-05/next/long.jsonl) used 28,009 tokens of synthetic inventory code. The initial extraction took 103.75 s. Continuing that conversation took 1.09 s and correctly connected the settings and function across three modules. Keeping the files identical and changing the question took 2.47 s. A required edit matched the reference syntax tree in 3.83 s. It generated at 21.13 tokens/s on that short answer. Keep stable files first and changing questions last. Unloading the model or using the single slot for an unrelated prompt can evict the cached work.

See the [timing table](results/2026-12-12/context-05/summary.tsv), [plan](CONTEXT_PLAN.md), [Q4_K implementation](dot-experiment/next/README.md) and [future-release checklist](portability/README.md). Two 32K trials took 23.08 and 23.05 seconds to process the same 6,412-token lookup as the original 34.97-second 8K test. Both context size and batch size changed. The first long test also overlapped a low-priority CPU build. The second had no concurrent build.

## Earlier 8K CUDA and sampling · 2026-12-12

**The 8K chat reached 40.80 tokens/s for new code and 59.02 for edits.** Two isolated tests on the same eight prompts gave nearly identical results. Keep using the usual launcher.

| Test | New code, median tokens/s | Edits, median tokens/s | Six new-code requests | Two edit requests |
| --- | ---: | ---: | ---: | ---: |
| [Snapshot](snapshots/2026-12-12-auto/README.md) | 34.98 | 55.72 | 62.56 s | 14.32 s |
| Tuned | 40.76 | 59.18 | 54.34 s | 13.77 s |
| Tuned repeat | 40.79 | 59.14 | 54.52 s | 13.80 s |
| [Live server](results/2026-12-12/tune-04/live/) | **40.80** | **59.02** | **54.17 s** | **13.77 s** |

New-code generation gained 16.6% against the snapshot. Including prompt evaluation, the live server delivered 1,949 generated tokens in 54.17 seconds, or 35.98 tokens/s overall. The six individual generation rates ranged from 36.31 to 45.12. Edits in this suite reuse large sections of their inputs. Automatic routing was correct on all eight tasks and [seven additional turns](results/2026-12-12/tune-04/live/turns.jsonl).

See [case results](results/2026-12-12/tune-04/cases.tsv), [trial summary](results/2026-12-12/tune-04/summary.tsv) and [journal](JOURNAL.md). The comparison uses the same six Python creation prompts and two edit prompts throughout. Two new-code replies hit the 512-token ceiling in the original and tuned runs. The two edits had the expected Python syntax trees. A text match reproduces the original mistakes too. No generated code was executed.

The tuned profile keeps the model, draft file, automatic routing and context unchanged. It loads [specialised GPU kernels](dot-experiment/iq2/FUSED.md) and a [CPU sampler](jetson/tune/compact.hpp) for eligible greedy requests. The kernel library only affects this process. Power, clocks and firmware stay unchanged. The launcher verifies the private library hashes on startup. For the previous setup, stop chat and choose `--auto`.

## Automatic routing · 2026-12-12

**Open chat normally.** One server chooses how to draft each reply. “Create a function to update records” uses the new-code path. “Refactor this function” enables prompt lookup. Include the source in the conversation so there is something to reuse. The model still checks proposed tokens. No second model load, classification request or system prompt is required.

The [English action lists](jetson/router/ROUTING.md) are compiled into a private copy of the server library. The rule looks at the latest user turn, skipping fenced and inline code. Ambiguous prompts can take the less efficient route. This only changes speculative decoding. Sending a message does not give Qwen4 filesystem access. See the [test plan](ROUTING_TEST.md) and [build instructions](CODING_RUNBOOK.md#automatic-routing).

[Pre-tuning live checks](results/2026-12-12/auto-03/comparison.tsv) chose the intended path for all eight benchmark requests. New code reached a median **34.87 tokens/s**, and the two edits reached **54.75 and 55.45**. Every answer matched the corresponding fixed profile, including the two cutoffs. [Seven follow-ups](results/2026-12-12/auto-03/turns.jsonl) also routed as expected. One server process handled all 15 requests.

Manual profiles remain available if needed. The launcher remembers the last choice. Run the following commands from the checkout.

| Workload | After running `./Qwen4.command stop` |
| --- | --- |
| Boost 32K automatic (default) | `./Qwen4.command --boost` |
| Wide 48K automatic | `./Qwen4.command --wide` |
| Fast 32K automatic (T6) | `./Qwen4.command --fast` |
| Project 32K automatic (previous) | `./Qwen4.command --project` |
| Tuned 8K automatic | `./Qwen4.command --tuned` |
| Original automatic selection | `./Qwen4.command --auto` |
| Write new code or chat | `./Qwen4.command --coding` |
| Update existing files | `./Qwen4.command --edits` |

The [power investigation](POWER.md) found ordinary MAXN at 918 MHz. [Bare-metal options and remote recovery](BARE_METAL.md) cover the risks of modifying startup or network services. Keep the working Linux and SSH setup intact.

## Coding round 2 · 2026-12-12

**Writing code.** On six fixed prompts the original median was 31.78, the updated median 35.01 (+10.2%). The two added tasks had a median of 37.21. All six answers were identical to the original, including failures. Four finished normally, five had an extractable function, and the lower-bound answer ended mid-assertion. The 1,949 generated tokens took 62.42 s including prompt time, down from 67.22 s. That is 31.22 tokens/s overall. The 40–50 goal remains open here.

**Editing files.** Matching the most recent eight tokens in the prompt allows up to 48 tokens of unchanged source to be proposed at once. Qwen4 verifies the proposal. In two [maintenance requests](jetson/edits.py), adding this lookup to the updated build raised the checkout edit from 38.48 to 55.27 and the event reader edit from 39.70 to 55.78. Together the requests took 14.70 s instead of 18.77 s including reading the prompts. Both outputs matched the expected Python syntax trees. This comparison covers two small modules and does not establish performance on an unfamiliar repository. No generated code was executed.

Four short Python requests were held constant while changing weights, sampling overhead, the draft vocabulary, depth, precision and CUDA settings. The recommended build only narrows the small drafter's choices. Qwen4 checks every proposal with the full target vocabulary. Clients still have access to all model tokens.

| Main weights with Q8 draft, depth 3 | Main file | Median tokens/s | Including prompt time | Peak sampled system RAM |
| --- | ---: | ---: | ---: | ---: |
| IQ1_S | 9.75 GB | 32.31 | 28.99 | 10,850 MB |
| IQ1_M | 10.83 GB | 33.02 | 30.02 | 12,415 MB |
| IQ2_XXS | 11.88 GB | 31.68 | 28.15 | 12,874 MB |

Each uses the same 11.52 GB table on disk. The original IQ1_M setup generated 31.14 tokens/s on these four tasks. One IQ1_M response hit the cap during extra explanation after the code. All three models missed a short slicing check. The unmodified CUDA backend stays in use. The device reported MAXN with a 918 MHz GPU ceiling. Linux, boot configuration and power mode are unchanged.

Read the [quality and SSD findings](QUALITY_AND_SSD.md), [plan](CODING_PLAN.md), [journal](JOURNAL.md#2026-12-12--coding-round-2) and [runbook](CODING_RUNBOOK.md). See the [comparison](results/2026-12-12/coding-02/summary.tsv) and [individual tasks](results/2026-12-12/coding-02/tasks.tsv) for the measurements.

## First round · 2026-12-12

**24 trials on one Orin NX in MAXN.** Each trial used the same five prompts twice. The table shows median generated tokens/s. These are short inputs, including the 8K configuration. The code prompt hit its 192-token cap, so also check the longer validation answers. The difference between the two best combined medians is under 1%.

| Profile | Prose | Code | Combined | Short checks |
| --- | ---: | ---: | ---: | ---: |
| IQ1_S plain | 16.43 | 16.48 | 16.43 | 4/6 |
| IQ1_M plain | 15.85 | 15.88 | 15.85 | 6/6 |
| IQ2_XXS plain | 14.93 | 14.96 | 14.93 | 4/6 |
| IQ1_M native MTP 2 | 23.22 | 30.41 | 26.82 | 6/6 |
| IQ1_M mixed Q4 draft 4 | 19.06 | 34.43 | 26.59 | 6/6 |
| IQ1_M mixed Q8 draft 3, 4K | 22.86 | 32.84 | 27.84 | 6/6 |
| **IQ1_M mixed Q8 draft 3, 8K** | **22.90** | **32.70** | **27.71** | **6/6** |

The two 4/6 baselines sorted correctly but added Markdown around a JSON-only answer twice. Six successes cover only three distinct checks. IQ1_M offered a useful balance of formatting, speed and memory. In the 8K trial, the median time to first visible output on the two longer questions was 0.69 s on a loaded server. Peak sampled system RAM was 12,003 MB and peak board power was 18.96 W. A cold start took 22 s. See the [full comparison](results/2026-12-12/summary.tsv).

- [Journal and handoff](JOURNAL.md) records what changed, failed and helped.
- [Test plan](PLAN.md) and [prompts](jetson/bench.py) define the initial comparison.
- [Hardware review](HARDWARE.md) covers the RTX 3090 demo, MiniMax MFlashKV, the NX and the choices behind the installation.
- [2026-12-12 records](results/2026-12-12/) contain the installation scripts and measurements.

## Longer answers on the original round 1 setup

All [16 responses](results/2026-12-12/20261212-134242/results.jsonl) finished normally with the larger output allowance. The code median was **30.74 tokens/s** and prose **20.77 tokens/s**, each from two prompts repeated twice. Across the eight longer answers the median was 26.75 tokens/s, with 24.22 generated tokens per wall-clock second including prompt time. The target holds for those coding tasks. It remains open for prose.

Two invoice answers used Markdown around correct JSON and a coding answer missed the exact format and assertion count. The [schema-based follow-up](check_api.py) returned valid JSON. A single 6,412-token retrieval question also succeeded after about 35 seconds of prompt processing. See the [API results](results/2026-12-12/api/spot.jsonl) and [next steps](JOURNAL.md#handoff).

## Layout

The Mac holds this project. The Jetson holds the installation in `$HOME/qwen4`. Use `ssh jetson` from the Mac. The scripts assume that folder, the existing `${QWEN4_VENV:-$HOME/qwen4/.venv}`, and CUDA in `/usr/local/cuda`. Keep weights, binaries, private chats and unrelated experiment files out of Git.

## Repeating a measurement

Check the Jetson is idle before using shared memory. Stop the chat server first, then run a single trial from the Jetson installation directory. The trial arguments select the weight version, MTP depth (0 disables it), context length and optional extra llama-server flags. Port 18094 is for benchmarks only.

```sh
cd ~/qwen4
nohup ./trial IQ1_M 1 4096 >"logs/trial-$(date +%Y%m%d-%H%M%S).log" 2>&1 < /dev/null &
```

Every attempt creates a new directory in `runs/`. Check the command, server log and exit code before interpreting results. The launcher only signals its own processes. For a new round, copy the evidence to a new dated directory on the Mac and run `python3 summarize.py <path-to-runs>`. Check the output text before promoting a speed result. Preserve the baseline and failed attempts, add a journal entry, and update the recommended profile only after a live smoke test. Record the time, model hash, runtime revision and mode if any differ.

## Rebuild reference

The initial source is [llama.cpp 1f48d0c](https://github.com/ggml-org/llama.cpp/commit/1f48d0c2dfbd2677bfd728649b71ef49e93afa80) and the weights are [Unsloth Qwen4-35B-A3B](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/tree/3260a77d6f04ad2a5b227b1915b6a1d148140fad). For a fresh installation use an empty directory. Follow the recorded build script with the pinned revision checked out before configuration. Fetch the pinned HF model API response with `?blobs=true` as `registry.json` and use the main downloader once. The separate fetch scripts are historical parallel transfers. Verify the checksums against the saved manifest. Copy the contents of `jetson/` into that installation folder. The n-gram table is shared between the three main files and passed explicitly via `--ple`.

## Reading the results

Run `./collect.sh 2026-12-12` from the repository to refresh the [trial table](results/2026-12-12/summary.tsv). Each run has its launch command, public test completions and timing fields in `results.jsonl`, and one-second `tegrastats` samples. Full build and server logs remain on the Jetson. Raw command records there may include a trailing space. The checked-in copy strips that space. Peak swap includes earlier use, so compare with the trial's `before` snapshot.

- The median covers four generations, two repeats each of prose and code. Short checks count a math result, a city and a valid numeric JSON array, twice each. A fenced JSON array fails. `nonstop` counts answers lacking a normal stop. The original code cap was deliberately kept fixed after truncation was seen.
- `mtp2` means two draft tokens using Qwen4's own prediction layer. `mixed-q8-df3` means the separate Q8_0 DFlash2 drafter proposes three tokens using the experimental mixed attention input. The directory name records only native MTP depth. Consult the method column and exact command for the other settings.
- To recreate the experimental shared library, run `${QWEN4_VENV:-$HOME/qwen4/.venv}/bin/python build_mixed.py` in the Jetson installation with Ninja from that venv in PATH. This uses the pinned Ninja build's existing object files. It writes to `mixed/` and leaves the original library available. Check the loaded path in the trial's `library` file. The change is local to our DFlash2 setup. See the [upstream investigation](https://github.com/ggml-org/llama.cpp/pull/33879).
- The server listens only on Jetson loopback. No system service starts it at boot. The SSH tunnel listens only on Mac loopback. Anyone with access to either machine's local ports can use the endpoint. Closing the browser leaves the server available. After ten idle minutes it can unload the model and reload on demand. Stop it before running a separate experiment that needs the memory.
