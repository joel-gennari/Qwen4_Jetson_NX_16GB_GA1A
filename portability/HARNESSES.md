# Keep GA1A useful across model upgrades

**Project goal · 14 December 2026.** Keep reasoning strategies, tools, verification, context selection and the evidence needed to evaluate them independent of the model. A stronger model may make planning or self-correction more effective by producing better plans or catching more mistakes. It could also leave fewer errors to fix. Test both possibilities at every upgrade.

## Design boundary

| Reuse | Replace or qualify per model |
| --- | --- |
| [Task routing and manual controls](../chat/specialists.py), [decomposition and review](workflows.py) | [Inference adapter](engines.py), model and checkpoint identity, request format, decoding settings, budgets, stop reasons, reasoning separation |
| [Data-only calculations](../quality/calculation51/README.md), [reviewed feedback](../quality/plan46/README.md), [scoring](../quality/loop51/README.md) | Ability to select a tool and supply valid arguments, follow failure evidence and preserve a correct answer |
| [Focused file selection](../project_context/README.md), [exact symbol retrieval](../index/README.md), [explicit project notes](../memory/README.md) | Tokenizer, usable context length, template overhead and first-answer cost. Retest exact symbols before expanding retrieval. |
| [Pinned data and disjoint samples](../quality/bench51/README.md), grading rules, regression sets and comparison reports | Throughput, cache policy, runtime integrity, weights, supported hardware and safe resource envelope |

Keep model IDs, endpoints, quantisation and provider options out of the task selector, calculator and scoring rules. An adapter receives only an opaque ID and the request. It returns the visible answer, completion status and measurements. Never send evaluator labels, hidden tests or another model's answers. Keep private state in one directory per model, revision and run. Never use generated code as an unrestricted tool.

## Repeat the comparison

Start with the [data, scorer and guest setup](../quality/loop51/README.md#before-running). Use the current checkout for **both** models. Freeze the workflows before comparing. The [upgrade runner](recheck.py) tests a direct answer, the full guidance for the locally selected task (including opt-in profiles), plan then answer and an independent review of the direct answer. The latter two charge both calls. A cutoff or failed first stage cannot count as a successful correction. Grades are unavailable during generation. The driver preserves the direct response even if a later stage loses a solve.

The current board uses the [guarded boost profile](boost.json). For an already qualified, separate local chat server, copy the [example settings](loopback.example.json) outside Git. Supply its real served model ID, exact revision, loopback port and supported settings. The local adapter supports a nonstreaming chat-completions response with a separate final answer field. Use a server with its own resource controls. No credentials, remote URLs, redirects, model downloads, system changes or service restarts. The generic adapter rejects both reserved Jetson ports. A different device runtime needs its own qualified guard and adapter.

```bash
# From the source checkout. D, W and GOOGLE come from the setup above.
"$W/venv/bin/python" -B -m portability.recheck \
  --config portability/boost.json --work "$W/current" \
  --data "$D" --wasm "$W/python-3.12.0.wasm" --google "$GOOGLE"
"$W/venv/bin/python" -B -m portability.recheck \
  --config "$W/next.json" --work "$W/next" --prior "$W/current/report.json" \
  --data "$D" --wasm "$W/python-3.12.0.wasm" --google "$GOOGLE"
```

The default runs the fixed ten-question comparison set per suite. Use the same `--suite` or `--split` on both sides for narrower checks. These examples become regression tests after use. Reserve fresh questions for confirmation. Running the same command again checks and reuses private checkpoints. Changed inputs, response hashes, model settings or workflow fingerprints require a fresh directory. The report is private. Compare the aggregate results before promoting changes.

## Decide what carries forward

1. Measure gains against **each model's own direct answers**. Record previously failed tasks recovered, correct answers damaged, formatting errors, invalid tool requests, incomplete calls and cost. Compare strict and functional code scores. Never give credit for a second reply simply because it agrees.
2. Read `change_in_gain` as the new model's net additional solves minus the old model's net additional solves. If planning changes 6 to 7 and later 7 to 10, its added benefit grew by two. The improvement from 6 to 7 in the underlying direct answer is separate. A ceiling can reduce the available gains. Report the number of recoverable errors and the proportion repaired as well.
3. Separately check [bounded tool selection](../quality/calculation51/README.md), [targeted fixes after visible failures](../quality/IMPROVING.md) and retrieval with identical approved synthetic repositories, a fixed context budget and exact symbol checks. Keep these outside unaided scores. The automatic four-workflow comparison does not execute feedback loops on private repositories.
4. Re-evaluate a previously rejected strategy when the model changes. Retain the old evidence and record any budget or capability mismatch. Promote only after independent confirmation. Keep manual controls and a direct fallback. Review [device qualification](README.md) before changing a serving profile.
