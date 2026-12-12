# Next experiments

## 1. Separate repair correctness from response formatting

The [12-task repair test](quality/repairs/README.md) covered four questions each in Python, C++ and JavaScript. Too many replies broke the required output format to isolate programming skill. Freeze a new set of open-ended tasks with reviewed, language-specific grading. Compare materialized edits with the constrained format on separate development prompts. Keep the three original tasks as regressions. Do not tune against held-out inputs or execute arbitrary model output.

## 2. Reconsider automatic selection on independent problems

The current English heuristic missed solutions that Full got right. Keep it behind the explicit experimental setting. Compare future rules against Off, Short, Full and a manual choice declared before inference. Require retention of every Full solve and at least 20% lower total wait in each pass. Keep the per-request override and exclude reasoning from memory.

## 3. Improve project recall without sacrificing exact matches

Use the [private workload registry](SETUP.md) to sample small and large tasks. Freeze the question, expected modules and necessary line ranges locally before inspecting results. Compare keyword retrieval, optional word expansion and dependency expansion at equal byte budgets. Record top-four hits, useful context, cold and warm latency and actual task success. Keep real queries, file names, excerpts and labels private. Share aggregate counts and independently written fixtures only.

## 4. Pursue 50 tokens/s and shorter cold reads

Use the [fresh T7 trace](jetson/round8/README.md) to prioritize work on the fused IQ2_XXS projection. Optimize one high-cost operator at a time and require parity checks before timing complete requests. Compare at least three alternating paired runs with the present 32K profile. Track editing, wall time and answer cutoffs separately. Test 20K and 28K initial reads and changed suffixes. Keep the 48K option available. Avoid changing boot settings, clocks or networking. Use the existing thermal guard and only one active test server.

## 5. Prepare a public release

Rebuild from a clean installation on a second Jetson, verify the upstream distribution terms, select a license for original contributions, repeat the privacy review and test the packaged archive. Keep compiled binaries, weights and raw logs separate. For a new model start with the [migration checklist](portability/README.md). Re-test tokenization, draft compatibility, cache layout and coding quality before carrying any performance claim forward.
