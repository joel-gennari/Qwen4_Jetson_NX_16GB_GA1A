# Round 108 · First-pass answers with GA1A guidance and Short

The owner requested moving to quality after the IQ2_S gate trial, ahead of the 47.37 tokens/s goal. Keep the owner service and speed target unchanged. Use the best retained, isolated ISTA build and the matched IQ1_M control. This is a development comparison of answer selection. It cannot establish working repairs or general intelligence.

## Plan before scoring

**Hypothesis** — Brief checks may improve exact answers to constrained questions. With identical guidance, a separate 512-token reasoning budget may help on combinatorial problems. Both changes cost time. Compare within each model on the same [12 new tasks](tasks.py). Keep the six RESERVE tasks completely out of this run. No retries, answer selection, tools, feedback, model output execution or grading during generation.

1. Send the original question directly, thinking off.
2. Append the unchanged [GA1A upgrade comparison guidance](../../portability/workflows.py) using the full research specialist selected locally, thinking off. This is the existing comparison harness. The production automatic selector enables fewer profiles.
3. Use the identical guided prompt with Short. Check the separate reasoning signal and discard that text. An unexpected signal disqualifies a budget comparison. Keep all requests in the scores.

Cycle through all six orders twice within each model. Use the same pinned contract template, 2K context, batch 128, no prompt reuse, depth four Q8, r6 coding route, greedy seed 1, presence penalty 1.5 and 768 total tokens including any thinking. Count rendered inputs before dispatch. Check correct Off and Short smoke replies on both loads. Use one load per model, GA1A first. Timing is descriptive and includes all scored requests, excluding startup, smoke and separate token counting. This is not a paired engine speed trial.

**Scoring** — Require a normal stop and exactly the expected letter or decimal integer after trimming whitespace. Compare against the [Mac-only keys](keys.py). Charge wrong choices, formatting failures and cutoffs separately. Count gains and losses on individual tasks and report elapsed seconds. A net gain of at least two solves over the preceding condition without extra delivery failures or signal mismatches earns further testing on unseen problems. Preserve the original for all other cases. No default follows from this screen. Patch questions test four-way repair selection. Confirm any broader coding claim separately with hidden function and caller checks.

**Safety and rollback** — Use the [isolated device procedure](../../AGENTS.md#run-jetson-experiments-safely) on a verified idle slot only. Check hashes, clients, prior service, lock, telemetry and loaded maps. Stop at 75 °C or below 1,200 MiB available. Restore the original 32K boost72 with r88, release the lock, restore the attached gateway and verify access. Do not export logs, prompts from real work, reasoning or free text.

Run `python3 -B -m unittest discover -s quality/ista108`, then `python3 -B -m quality.ista108.bundle "$scratch/NAME"`. Transfer to a fresh owner-only directory below the runtime, use `nohup bash NAME/run compare >NAME/run.log 2>&1 </dev/null &` from there with NAME relative to the runtime root. Only the public questions and instructions go to the device. After recovery copy verify.csv, exit and the numbered CSV, JSON, JSONL and exit files. Run `python3 -B -m quality.ista108.report "$results"` locally. Keep all used tasks out of future independent trials.

## 17 December 2026 · Development results

[Scored conditions](../../results/2026-12-17/lab-108/compare/summary.json) · [GA1A measurements](../../results/2026-12-17/lab-108/compare/0.jsonl) · [ISTA measurements](../../results/2026-12-17/lab-108/compare/1.jsonl)

| Package and condition | Patch /4 | Maths /4 | Logic /4 | Total /12 | Format | Cutoffs | Request seconds |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| GA1A direct | 3 | 0 | 0 | 3 | 5 | 0 | 39.61 |
| GA1A guided | 4 | 0 | 0 | 4 | 2 | 0 | 28.18 |
| GA1A guided Short | 4 | 3 | 0 | 7 | 1 | 0 | 110.68 |
| ISTA direct | 2 | 0 | 0 | 2 | 4 | 2 | 63.89 |
| ISTA guided | 3 | 0 | 0 | 3 | 0 | 0 | 21.69 |
| ISTA guided Short | 4 | 4 | 0 | 8 | 3 | 0 | 121.59 |

All 72 scored requests matched their intended reasoning signals. GA1A Short cleared the development criterion. ISTA Short gained five answers and lost none, at 5.6 times the guided request time. Three failures on logic moved from wrong integers to invalid output. This misses the predeclared delivery condition. Neither model solved any logic question. The only difference between their Short solve sets was the dye question, which GA1A failed to deliver in the requested format. A one-question difference on this screen cannot establish a stronger model.

Keep Short experimental. Compare a concise, domain-specific prompt with guided Short while keeping both budgets fixed. All 12 development tasks are used. The reserve set was withheld from this screen. The owner service and gateway recovered. No production settings changed.
