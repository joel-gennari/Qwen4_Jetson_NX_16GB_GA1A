# Can two file reads share a Cline turn?

**15 December 2026 · Local compatibility check.** [DeepSeek’s release notes](https://api-docs.deepseek.com/news/news261214/) attribute shorter tasks in V4.1-Flash-1214 to fewer waits for tools at roughly the same output length. If two independent files are already known, requesting both at once could avoid a model turn on GA1A. The first question is whether our text client will actually deliver both results.

## Round 58 · Explicit read pair on Qwen4

**Use [`/read-pair`](../../chat/CLINE.md#read-two-files-together) when both paths are already known.** The bridge makes the two proposals locally. It skips the planner and the model call normally used to propose tools. Cline owns both reads and permissions. The answer model gets the original request and both results. Ordinary requests are unchanged.

| Three fresh lookups | Verified answers | Model calls | Seconds per task | Median |
| --- | ---: | ---: | --- | ---: |
| Ordinary Qwen4 with Check task | 3/3 | 9 | 12.918, 15.753, 9.074 | 12.918 s |
| Explicit pair | 3/3 | 3 | 2.884, 3.032, 2.782 | 2.884 s |

**What saved time?** Even the ordinary model proposed both files together on all three tasks. Both paths used one tool follow-up. The explicit pair avoided two generations per task. These times compare the entire workflows, including token counting, generation and verification. They cannot isolate filesystem parallelism. No actual files, network round trips to a workstation, Cline system prompt or human approval time were included in the Jetson measurements.

[Plan and amendments](PLAN.md) · [Final runs](../../results/2026-12-15/lab-58/final.json). One idle 32K boost slot, greedy seed 1, normal prompt caching, Short, idle review off. A compact Cline-style client supplied fixed file results for matching requests only. No generated action ran. The first six rows replay earlier cases. All six passed. Cases 6–8 were new and alternated which path went first. All 18 generation calls matched logged dispatch counts, including the controls. Peak 47.656 °C, minimum available 1,796 MiB. Preflight counts matched reported input including cached tokens on all 51 calls across the three completed runs.

**Earlier attempts.** An opening control triggered a private draft. The initial dispatch check and a separate idle check both stopped before the draft finished. The revised test waits for that work and counts the unanswered clarification as a failure. In the [first completed trial](../../results/2026-12-15/lab-58/first.json), the command with Check task answered two of three, the ordinary path asked three questions and each made six calls. [Explaining Cline’s role to the planner](../../results/2026-12-15/lab-58/hint.json) solved the previous miss but lost an earlier solve. On three new tasks with the file format specified both paths passed. The regression ruled out the hint. The final shortcut makes the requested operation explicit. Use ordinary chat if a decision is needed before requesting the files.

**Recheck locally.** Run `python3 -B -m quality.tool_reads.bridge` with the same CLI prerequisites below. This [end-to-end fixture](bridge.py) sent the command through the real bridge. The scripted model received both markers on its only call. The [HTTP tests](../../chat/test_request_usage.py) also exercise invalid paths, pending decisions and context overflow. VS Code approval behaviour remains untested.

For an isolated development replay, [prepare](prepare.py) a fresh private directory outside the checkout with `python3 -B -m quality.tool_reads.prepare "$work/batch"`. Follow the [device checks](../../AGENTS.md#run-jetson-experiments-safely) and use the [live client guard](../decomp45/run) from the runtime root on idle boost. The [trial](trial.py) requires the guard. Preserve only the checked numeric results and stop codes. This is a used workload.

## Scripted Cline comparison

Run `python3 -B -m quality.tool_reads.check` from the root on macOS with Node, sandbox-exec and npm Cline CLI 2.14.0. The [script](check.py) reuses the [isolated Cline fixture](../cline55/README.md). Each task has a fresh client profile, two synthetic files and a scripted loopback provider. The provider returns one XML `read_file` per reply in the control. The candidate puts both in one reply. Repeat with the order reversed. End with a fixed completion marker regardless of what was read. Check that the files are unchanged.

Marker 0 comes from `labels.txt`, marker 1 from `defaults.txt`. Neither may appear in the opening request. Both must appear in the user data returned by Cline before completion. Seeing an XML instruction or the final completion alone earns no credit. This measures which file results reach the provider, without measuring read concurrency, model quality or elapsed time. It uses no Jetson, model-generated actions or user projects.

### Results from the scripted provider

| XML order | Separate replies, markers after each read | Grouped reply, markers after both reads |
| --- | --- | --- |
| Labels then defaults | 0 → 0 and 1 | 0 and 1 |
| Defaults then labels | 1 → 0 and 1 | 0 and 1 |

Both orders delivered both markers. Each control made three provider requests including completion. Each grouped run made two. All four projects passed the file check. Cline handled the tools in this disposable CLI configuration. Test interactive approvals separately before drawing conclusions about other clients.

## What changed in DeepSeek?

DeepSeek dated [V4.1-Flash-1214](https://api-docs.deepseek.com/updates/) **14 December 2026**. Its [model card](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash-1214) reports the following scores against the October 1017 checkpoint. It used Claude Code for the new coding results. These figures cannot separate the effects of training, prompts, tool scheduling and the client.

| Test | October | December |
| --- | ---: | ---: |
| Terminal-Bench 4.1 | 39.2 | 61.1 |
| Terminal-Bench Science 0.1 | 11.3 | 46.5 |
| SWE-sweep | 4.9 | 13.1 |
| OSWorld 2.1, 82 offline tasks | 74.9 | 83.3 |
| THU-ResearchMath, 65 private problems | 42.7 | 65.7 |

* **Model and training.** The [October](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash-1017/tree/08c8657f02291e11b6f6b63e0e16014f8e748518) and [December](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash-1214/tree/1589ebaad349c28fa53ee02584ff0b48c1728522) releases have byte-identical `config.json` and `inference/model.py` files. The context setting, cache sharing across layers and draft block size were already present. DeepSeek reports joint training on NVIDIA and Ascend 950DT hardware. The announcement gives no reproducible training recipe or controlled attribution of the quality gains. Its internal kernel benchmark measures code the agent wrote for Ascend hardware. It gives no Jetson throughput estimate.
* **Tool scheduling.** A single inference slot can propose multiple independent reads in one turn. Even if the client reads files serially, that can eliminate a full trip through the model. Keep tools and approvals in the client. Measure time to a correct answer, including approvals and repeated prompt processing. Never bundle a read that depends on a previous result.
* **Tokenisation.** The [December encoder](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash-1214/blob/1589ebaad349c28fa53ee02584ff0b48c1728522/encoding/encoding.py) adds `tokenize_prompt` and tracks which parts of the prompt are template controls. Identical text in file contents or user input can instead be encoded literally. [October’s encoder](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash-1017/blob/08c8657f02291e11b6f6b63e0e16014f8e748518/encoding/encoding.py) lacks this mechanism. For GA1A, test that literal template examples in source files leave message boundaries and token counts intact. Keep model-specific token handling in the adapter.

## What carries over to a 16 GB Jetson?

**16 December recheck.** The [December announcement](https://api-docs.deepseek.com/news/news261214/) and [model card](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash-1214) describe faster completion through parallel tool requests at similar output lengths. They give no corresponding Qwen4 decode rate. GA1A already saves two model calls when both paths are known. The next useful comparison is time to a verified answer when the paths must first be discovered. Group only independent reads after that discovery step.

A second idea comes from [DeepSeek’s tool guide](https://api-docs.deepseek.com/guides/tool_calls/). Keep a small stable set of tools visible. Append the full description of another tool only when required, leaving the cached beginning of the conversation intact. DeepSeek documents deferred loading for its Anthropic and Responses interfaces. Its Chat Completions interface lacks this option. The [GA1A bridge](../../chat/editor.py) currently accepts Cline XML and text, so any equivalent experiment belongs in the client that owns the catalogue.

[Round 78](../loading78/README.md) applies this idea to the operation descriptions GA1A controls. A user can select a calculator operation without a discovery turn. Cline still owns its XML tool catalogue.

For a future client trial, compare a full catalogue, a fixed small catalogue and on-demand loading on the same fresh projects. Count total input, uncached tokens, extra discovery turns, wrong or missing tools, time including approvals and independent checks passed. The smaller catalogue should earn its place by protecting verified answers and saving time or context after counting discovery. Preserve the complete task and each access decision.
