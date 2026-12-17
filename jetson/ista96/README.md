# Round 96 · ISTA GSQ-RCO IQ2_S on the Orin NX
**Keep IQ1_M boost72 at 32K.** ISTA IQ2_S ran on the same Orin NX and passed all three exact edits. It solved two fewer fresh repairs and generated long code 36.9% slower. Both sides of this trial used a 2,048-token slot and batch 128. The trial does not establish that IQ2_S fits the full production context.

## Matched results

| Measure | IQ1_M + IQ4_NL table | ISTA IQ2_S + BF16 table |
| --- | ---: | ---: |
| First-pass repairs | 6/12 | 4/12 |
| Verified fixes per hour on this short sample | 349 | 220 |
| Long code generation, tokens/s | 51.53 | 32.54 |
| Including request overhead, tokens/s | 48.93 | 31.41 |
| Total wait across six long requests | 123.30 s | 180.98 s |
| Generation ms per verification pass | 73.36 | 115.71 |
| Proposed tokens accepted on long code | 69.4% | 69.0% |
| Exact edit syntax trees | 3/3 | 3/3 |
| Edit generation, tokens/s | 59.31 | 52.81 |
| Minimum available memory | 3,363 MiB | 1,458 MiB |
| Peak temperature | 50.718 °C | 50.593 °C |

[Paired timing](../../results/2026-12-17/lab-96/pairs/summary.json) · [Restricted grading](../../results/2026-12-17/lab-96/repairs.json). All three pairs favoured IQ1_M on long code. Both models finished all six requests and delivered parseable Python. The control generated 6,033 tokens versus 5,685 for ISTA. Each [pass](../../BARE_METAL.md#one-pass-through-the-model) took about 58% longer on ISTA despite similar draft acceptance. Before any kernel work, profile the cost of verification by tensor format.

The 12 new projects had 3,473 hidden helper checks, 1,161 hidden caller checks and one visible example each. Both models solved crossing, turns and dip. Only IQ1_M solved balanced, coupons and prepaid. Only ISTA solved delays. IQ1_M ran out of tokens on delays. ISTA supplied extra prose on coupons, which failed whole-response parsing. Its ring answer could loop forever on all-zero input and exhausted the restricted worker’s CPU budget. Each model delivered eleven single functions. These are small, model-specific results with thinking off. The repair rates extrapolate from about one minute of requests per model.

The 1,458 MiB low leaves 258 MiB above the guard. At the [existing cache layout](../../QUALITY_AND_SSD.md#actual-cache-footprint-and-mflashkv-decision), increasing the context from 2K to 32K alone would require about 750 MiB more. No full-window trial was attempted. All three sessions restored the original model, profile and attached gateway. The 12 repair cases are now used.

## Decision rules before inference

The owner requested an isolated comparison of [ISTA IQ2_S](https://huggingface.co/ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF/tree/38e9fe264223145a2c0b52e77d569da0a1161e9f) with the existing IQ1_M. Test whether it solves more new repairs while maintaining at least 90% of the matched boost72 generation rate. Also require at least 90% of the historical [52.63 tokens/s](../load86/README.md) for comparable speed to the deployed system, no fewer passing edits and no additional long generation cutoffs. Keep the serving 32K profile. A smaller context can only qualify for further testing.

- Use the release's BF16 n-gram table, mapped on demand, and both [pinned hashes](weights.sha256). This compares complete model packages. The lookup precision changes along with the quantisation. Do not infer the effect of one tensor type from overall performance.
- Start with one 2,048-token slot, batch and physical batch 128, greedy seed 1, no thinking, no prompt reuse, MAXN, 918 MHz ceiling. Protect SSH with the [one-second guard](../tune/monitor.py) at 75 °C or below 1,200 MiB available. Require a correct digit on every startup, verify mapped libraries, inspect dispatch and exit status. On failure restore the saved owner service. Do not relax the guard.
- Screen the target alone on unmodified llama.cpp, then the GA1A stack with stock CUDA, then the same stack with down72. Compare the last two for exact output, lengths, proposal counts and routing on the [three 192-token probes](../../quality/repair62/speed.py). This is a compatibility screen, one load per setting. Use depth four with Q8 DFlash2 first. If RAM prevents it, try the existing Q4_K_M draft on both sides. If necessary reduce batch, then consider an isolated partial offload. Use only the separate probes for tuning.
- Compare IQ1_M and IQ2_S in three alternating pairs AB, BA, AB with matched settings. Each server gets two of the [six long development prompts](../speed71/README.md), one existing edit and four new [helper repairs](repairs.py). Count total generated tokens divided by summed generation seconds, request throughput, long Python parsing and exact edit AST separately. No long timing or edit output is executed.
- Each repair allows one 768-token attempt with a visible example. Grade the whole response with the [Round 62 parser and grader](../../quality/repair62/evaluate.py), including the reviewed islower option. Require normal completion, one plain or fenced function with the exact signature, unchanged inputs and all helper, visible example and hidden caller checks. Report delivery and functional failures separately. Count verified fixes per hour using request plus restricted grading time. Exclude startup, transfer and human review. Keep all test banks on the Mac. No repair is fresh after the comparison.

## Reproduce on the reference system

Follow the [device procedure](../../AGENTS.md#run-jetson-experiments-safely) and [gateway instructions](../../ga1a_os/AUTOSTART.md). This launcher requires the awake, idle boost72 profile and its attached reference gateway. A restart rotates credentials. Keep weights in a private directory at `~/qwen4/ista96` on the Jetson. Obtain the main IQ2_S shard and `ngram/Qwen4-35B-A3B-ngram-BF16.gguf` from the linked revision. Use the two names in weights.sha256 and copy the manifest there. Check hashes and [inspect the headers](../../portability/README.md#inspect-a-candidate) against the baseline before proceeding.

From the checkout run `python3 -B -m unittest discover -s jetson/ista96` and `python3 -B -m jetson.ista96.bundle "$scratch/run96"` in a disposable directory. Transfer only the generated bundle to a fresh directory under the runtime. From ~/qwen4 launch `nohup bash run96/run first screen 2048 128 4 Q8_0 >run96/first.log 2>&1 </dev/null &`. Wait for restoration and verify the idle slot, lock, profile, gateway, maps, telemetry and exits. Use a fresh output name with `probe` for just the two CUDA configurations or `paired` for the six matched arms. Never restart an interrupted scored comparison as fresh.

Collect the numbered JSON, JSONL, CSV and exit files and the overall exit. Keep logs and private responses outside Git. Run `python3 -B -m jetson.ista96.report "$results"` to validate timing. Only after inspecting every synthetic repair, add the corresponding numbered .private files in a disposable Mac directory and use `--reviewed` there to grade. The public timing report needs no generated source.

### Additional depth screen

After the first three probes, test whether the cost of the fourth proposal exceeds its benefit at the observed acceptance rate. Use `depth 2048 128 4 Q8_0` for one tuned load each at depth four and three on the same three probes. Prefer depth three only if it wins on both pooled generation and wall rate and at least two individual generation rates. The following paired trial keeps the selected depth the same on both models. This selection screen cannot establish a throughput improvement by itself.

## Compatibility and tuning · 17 December 2026

Installed only the two verified files in the isolated Jetson directory. The main shard is 13,386,391,840 bytes and the BF16 table is 40,960,917,696 bytes. Both SHA-256 digests matched the pinned release. The [header inventory](../../results/2026-12-17/lab-96/inventory.json) matches the [control](../../portability/baseline.json) on architecture, model hyperparameters and all 248,320 token IDs in order. The tokenizer metadata differs on `tokenizer.ggml.clean_spaces` (absent on ISTA, false on the control). The embedded templates differ. Both matched arms used the existing contract template. No new CUDA code or persistent runtime settings were installed.

| IQ2_S setup | Generation tokens/s | Including requests | Minimum available MiB |
| --- | ---: | ---: | ---: |
| Stock, target alone | 14.47 | 13.24 | 2,335 |
| GA1A with stock CUDA, depth four | 21.72 | 19.05 | 1,635 |
| GA1A with down72, depth four | 25.28 | 21.84 | 1,591 |
| Repeat down72, depth four | 25.28 | 21.78 | 1,666 |
| Same library, depth three | 24.41 | 21.18 | 1,684 |

[Compatibility screen](../../results/2026-12-17/lab-96/first/summary.json) · [Depth screen](../../results/2026-12-17/lab-96/depth/summary.json). Each row covers one startup and three capped 192-token prefixes. All three tuned dispatch markers appeared, and changing only CUDA preserved every prefix hash and all proposal counts. Both depth-four configurations using GA1A accepted 375 of 780 proposed tokens. Three proposals improved acceptance fraction to 354/651 but lost pooled generation and request throughput. Keep four for the comparison. These probes measure partial generation only.

The [specialised down projection](../../dot-experiment/down72/README.md) covers IQ2_XS, IQ2_XXS and IQ2_S. These formats occur in 22 of the 40 active ISTA down matrices versus all 40 on the control. IQ2_XXS also occurs in 15 gate and 15 up matrices versus 32 each on IQ1_M. The changed mix limits reuse of the existing optimisations. The counts alone cannot attribute elapsed time to an operator.
