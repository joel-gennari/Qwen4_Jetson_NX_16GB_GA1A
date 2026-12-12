# Does repeating internal layers improve Qwen4 coding?

**13 December 2026 · Reanalysis of published grades.** The clearest lead is shorter reasoning on focused repairs. Neither study establishes a reliable improvement in coding accuracy. These results use external inference runs and the publishers’ grades. They do not measure GA1A or change its defaults.

## Primary check

We knew the published totals before checking the [independent LiveCodeBench v6 data](https://huggingface.co/datasets/akhilaaa3/qwen4-35b-looped-vs-stock-eval). The criterion was a positive accuracy difference across all 175 matched questions with a two-sided exact McNemar p below 0.05. Both arms used Qwen4-35B-A3B FP8, one H100 each, xhigh, 28,672 output tokens, batch 80, matching prompts and seeds. Only normal stops counted. The source identifies a Step-40 adapter and LoopCD off. Keep these data separate from the later v2.2 results.

| Problems | Stock | Three passes | Gained | Lost |
| --- | ---: | ---: | ---: | ---: |
| All 175 | 100 | 106 | 13 | 7 |
| Easy 43 | 40 | 42 | 2 | 0 |
| Medium 52 | 37 | 38 | 3 | 2 |
| Hard 80 | 23 | 26 | 8 | 5 |

The difference was **+3.43 percentage points** (p = 0.263, approximate 95% interval −1.14 to +8.57 points using 20,000 paired bootstrap samples, seed 20). This misses the criterion. Cutoffs rose from 54 to 56, average output from 11,919 to 12,363 tokens and mean request latency from 224 to 458 seconds. Batched requests overlap. Their sum would overstate elapsed time.

## Exploratory comparison with the author’s v2.2 release

We paired the [published v2.2 rows and summaries](https://huggingface.co/sliderforthewin/Looped-Qwen4-35B-A3B/tree/1574631bdf25566d969a65292cc41234da4228c8/eval_v22) by question ID. All arms used xhigh with a 28,672-token thinking budget and the [author’s answer reserve](https://huggingface.co/sliderforthewin/Looped-Qwen4-35B-A3B). Each p compares the candidate with stock by swapping whole questions between arms, keeping all three LiveCodeBench seeds together.

| Suite | Passes | Correct attempts | Problems better / worse | Exact p | Mean thinking tokens | Suite seconds |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| HumanEvalFix | 1 | 161/164 | — | — | 549 | 107.73 |
| HumanEvalFix | 2 | 163/164 | 3 / 1 | 0.625 | 366 | 112.81 |
| HumanEvalFix | 3 | 162/164 | 3 / 2 | 1.000 | 298 | 76.65 |
| LiveCodeBench 60 × 3 | 1 | 117/180 | — | — | 10,711 | 585.78 |
| LiveCodeBench 60 × 3 | 2 | 102/180 | 8 / 17 | 0.058 | 10,366 | 900.96 |
| LiveCodeBench 60 × 3 | 3 | 120/180 | 10 / 6 | 0.651 | 10,747 | 1,354.09 |

The three-pass repair run used 46% fewer thinking tokens on average. Stock already solved all but three repairs. Competition coding showed little change in mean thinking length at three passes. Each timing is a single published suite total. Use new, harder repairs and matched local timing before choosing a runtime.

## Reproduce

Run `python3 -B quality/loop20/paired.py` from the repository root with internet access. The [script](paired.py) reads revision-pinned JSON in memory, checks pairings and prints aggregates. It never saves or executes model answers. Run the offline tests with `python3 -B -m unittest discover -s quality/loop20 -p test_paired.py`.
