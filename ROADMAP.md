# Next experiments

## 1. Check reasoning on more independent coding problems

Start with 12 new tasks, four each in Python, C++ and JavaScript. Include at least one multi-file change and one failure diagnosis in each language. Freeze hidden cases before running either mode. Compare off, a short budget and the existing 1,536-token reasoning budget. Keep input and total output limits matched. Record fully solved tasks, missed constraints, invalid replies, first useful output, total latency and repeatability. Keep the existing three tasks as regression tests. Do not tune against the new held-out cases.

## 2. Decide when thinking is worth the wait

Use only development prompts to compare a simple rule against always-on, always-off and manual choice. Evaluate on separate tasks. Recommend automatic selection only if it keeps the correct solutions of always-on and materially reduces total wait. Preserve a per-request override. Keep separate reasoning out of saved project memory.

## 3. Improve project recall without sacrificing exact matches

Use the [private workload registry](SETUP.md) to sample small and large tasks. Freeze the question, expected modules and necessary line ranges locally before inspecting results. Compare keyword retrieval, optional word expansion and dependency expansion at equal byte budgets. Record top-four hits, useful context, cold and warm latency and actual task success. Keep real queries, file names, excerpts and labels private. Share aggregate counts and independently written fixtures only.

## 4. Pursue 50 tokens/s and shorter cold reads

Profile the current T7 path again. Earlier GPU traces predate it. Optimize one high-cost operator at a time and require parity checks before timing complete requests. Compare at least three alternating paired runs with the present 32K profile. Track editing, wall time and answer cutoffs separately. Test 20K and 28K initial reads and changed suffixes. Keep the 48K option available. Avoid changing boot settings, clocks or networking. Use the existing thermal guard and only one active test server.

## 5. Prepare a public release

Rebuild from a clean installation on a second Jetson, verify the upstream distribution terms, select a license for original contributions, repeat the privacy review and test the packaged archive. Keep compiled binaries, weights and raw logs separate. For a new model start with the [migration checklist](portability/README.md). Re-test tokenization, draft compatibility, cache layout and coding quality before carrying any performance claim forward.
