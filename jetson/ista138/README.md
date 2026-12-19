# Round 138 · Thinking time on nine multi-file repairs

**ISTA solved 8/9 on its first attempt at 4,096 thinking tokens. Qwen4 solved 4/9.** At that setting ISTA took 86.63 seconds per project against Qwen4’s 111.88. Qwen4 generated tokens faster, but its workflow required two separate requests. These are replays on nine synthetic eight-file Python projects with the relevant paths specified. The [public report](../../results/2026-12-19/lab-138/summary.json) separates first attempts, corrections and shared calls.

| Workflow | Thinking tokens per call | Verified first pass | Hard subset | Seconds per project | Generation tokens/s | Estimated fixes/hour |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Qwen4 | 512 | 2/9 | 0/3 | 55.22 | 40.43 | 14.43 |
| Qwen4 | 2,048 | 4/9 | 0/3 | 90.28 | 38.59 | 17.68 |
| Qwen4 | 4,096 | 4/9 | 0/3 | 111.88 | 37.72 | 14.28 |
| ISTA | 512 | 4/9 | 0/3 | 39.18 | 33.27 | 39.70 |
| ISTA | 2,048 | 7/9 | 1/3 | 71.63 | 32.54 | 38.99 |
| ISTA | 4,096 | 8/9 | 2/3 | 86.63 | 32.33 | 36.86 |

The higher limits retained every earlier solve in each workflow. Qwen4 had four unverified pairs due to unsupported code at each whole-bank setting. The [diagnostic below](#understanding-the-larger-budgets) shows one grader limitation. At 4,096, Qwen4 reproduced 11 of the 12 single-file answers from 2,048 on the easier six, with only orchard’s second edit changing. All six grades stayed the same. ISTA reproduced all six pairs exactly. Its extra time went mainly to exchange and tollway.

**Recommendation.** Try 4,096 on difficult paired edits when first-pass correctness matters. For shorter waits, 2,048 captured three of the four additional solves. In the [supervised replay](#supervised-results), both starting budgets reached nine verified projects after corrections. The [ISTA workstation](../../ga1a_os/PROJECT.md#ista-thinking-modes) now offers Standard at 512 and Deep at 4,096. Ultra at 8,192 was outside this study. The Qwen4 settings above are lab controls.

## Frozen plan

A larger thinking budget might fix the algorithm errors in [Round 137](../ista137/README.md) without losing easier solves. Replay those nine used synthetic projects at 512 and 2,048 thinking tokens per request. On exchange, packing and tollway also test 1,024 and 4,096. Hold total reply capacity at 5,120 for every arm to prevent the answer competing with the larger thinking allowance. Keep proposals independent. Never supply hidden tests or retry based on a grade. No live user projects.

Measure the two workstation workflows. Qwen4 uses its single-edit project prompt and file selection twice in separate clean turns, once per target, against the original files. Keep its 1.5 presence penalty and excerpt limits. ISTA receives its unchanged paired prompt, complete files and zero penalty. Use the same original packages, six named paths, task requirements and example for both. Supply the single target in each Qwen4 request. No search follow-ups. Both use greedy decoding, cold inputs and 32K on the verified isolated builds. Compare within a workflow first. This is not an equal-compute model comparison.

Review replies privately on the Mac before restricted synthetic grading. Count each complete project once. Require applicable edits and all independent checks on both functions and the unchanged caller. Report visible verification separately. Include refused edits, cutoffs and time for both Qwen4 requests. Report counts for the hard three separately. Seek more verified fixes without losing any previous solve. Report losses and time even when the net score improves. Use no per-task selection of winners. Treat all results as development evidence only. Keep production settings unchanged.

Use the [reference lease and rollback](../../ista/BASELINE.md) for each stage. Verify hashes before an idle, authenticated, detached trial, require the one-second guard, at least 1,300 MiB observed and below 75 °C. Restore boost72, r88, access checks and idle status before continuing. Stop on restoration failure.

## Reproducing the study

Run the local `jetson/ista138` and `quality/ista137` unittest suites on the Mac first. Use a fresh private directory outside Git per stage, with `umask 077`. The [renderer](bundle.py) uses a model name followed by the per-request thinking allowance, for example `qwen4512` or `ista2048`. The 4,096 arms use two batches per model. Append `more` to run the other six cases after the hard three.

1. Run `python3 -B -m jetson.ista138.bundle "$scratch" "$label"`. Only the rendered requests and pinned runtime helpers go to the Jetson. Transfer that directory to a fresh private location under the runtime, verify its file hashes and follow [the idle checks](../../ista/BASELINE.md#recovery-checks).
2. In that directory launch `nohup bash run >trial.log 2>&1 </dev/null &`. Wait for exit zero. Check the telemetry, loaded libraries, original profile, hashes, slot, gateway smoke, lock and lab port after each stage. Stop on any failure.
3. Copy the JSON lines alone to `$scratch/$label.jsonl` and bring the numbered private answers back to the same scratch directory. Run `python3 -B -m jetson.ista138.review "$scratch" "$label"` and inspect the proposed edits as untrusted text. Only after review, repeat with `--approve-reviewed DIGEST` and save the JSON as `$scratch/$label-grades.json`. The Mac applies approved synthetic pairs on disposable copies and uses the restricted grader. No hidden grades return to the model.
4. Keep only the measurements and grades in [the results directory](../../results/2026-12-19/lab-138). Recompute with `python3 -B -m jetson.ista138.report`. The public report checks prompts, reply hashes, completion, delivery, verification counts and accounting. Regrading the actual edits needs the private replies.

The reasoning boundary is the server's generated-token position at the last streamed reasoning fragment. It approximates the amount of thinking. Fragment counts are not token counts. Near-limit means within four tokens of the cap or beyond it. No reasoning text is written to receipts. Request time includes input accounting, prefill and generation. Estimated fixes per hour also includes recorded verification and hidden grading, excluding startup, transfers, human review and service restoration.

Both models received the full target files, specification and caller. Qwen4 truncated only the supporting export file by 376 characters per project. ISTA used one request per pair. Qwen4 had twice the per-project thinking allowance available across two requests. The harness, inputs, penalty, placement and quantization differ, so a difference between columns cannot be attributed to weights alone.

## Separate supervised retry after the 2,048 run

The 2,048-token ISTA run solved seven of nine projects. Packing failed the visible intermediate check and tollway had an invalid pair. Before running any corrections, freeze a separate development policy. Use the same nine responses. Retain every visible pass. For each visible failure allow one native ISTA correction at 4,096 thinking tokens and 5,120 total. Use the existing component diagnostic or the normal regeneration prompt on delivery failure, without manual hints. Require all visible and independent checks again. Count every request, include both initial and retry time and never select a retry using a hidden grade. A successful replay remains a two-attempt result. The original Qwen4 single-edit workflow has no paired retry.

For the additional retry, keep the reviewed `ista2048` scratch folder and the visible failure file produced by its approved review. Run `python3 -B -m jetson.ista138.bundle "$scratch" retry4096 "$source"` with that directory as the source. Review as above with `--source "$source"` on both passes. Publish only the additional input manifest of hashes and settings alongside the measurements and scores. The report binds each correction to the failed proposal and feedback. The private review reconstructs and compares the actual correction prompts.

## Initial 512-token comparison

All nine ISTA answer hashes matched the [previous trial](../ista137/README.md), despite the larger reply allowance. Every ISTA request reached the 512-token boundary. Qwen4 reached it on 14 of 18 requests. Both models produced applicable edits for all nine projects. ISTA passed four projects, Qwen4 two. Neither passed a hard project.

Four Qwen4 second modules included exception statements that the restricted grader does not allow. These are unverified under that grader. Separate manual inspection also found concrete errors in each. Packing three weights of two with a limit of two leaves a sentinel of four instead of returning three crates. Tollway charges five for a single five-unit gate at step limit one even with the coupon. Orchard indexes beyond its table for one five-unit harvest with a picking limit of two. Broadcast looks up a missing channel for a single channel ID of one with budget zero. We did not relax the grader or execute those functions elsewhere.

## Extending the 4,096-token comparison

ISTA solved exchange and tollway on the first attempt at 4,096. The 2,048 and 4,096 packing replies were byte-identical and both failed the intermediate check. Freeze an extension to the other six projects on **both** workflows at 4,096 to measure the full cost and any regressions. Use the same settings and code paths. Combine the two disjoint batches by project, with every first attempt included. Keep 1,024 as a hard-project diagnostic only. Do not infer a whole-bank result from different budgets.

Also report a supervised replay on the 4,096 series if the eligibility, visible failure, original proposal and correction prompt are identical for each needed retry. Count the measured shared request once in each policy and report it explicitly as reused. If they differ, leave that replay unscored. No further corrections.

## Understanding the larger budgets

The [2,048-token ISTA first attempts](../../results/2026-12-19/lab-138/ista2048-grades.json) kept all four earlier solves and added orchard, antenna and exchange. Only exchange and tollway reached the new thinking cap. Exchange now tracked the cost of buying, the next-day restriction on repurchasing and the empty initial position. Tollway repeated a closing edit delimiter, so the pair was rejected. On the [4,096-token hard projects](../../results/2026-12-19/lab-138/ista4096-grades.json), tollway delivered an applicable pair and correctly tracked whether the coupon was spent. Packing ended its thinking near token 906 at all three higher budgets. It returned the same patch each time. All 1,304 hidden caller cases passed but the first function sorted weights by value instead of consignment code, missing 188 of its 511 independent checks.

[Qwen4 at 2,048](../../results/2026-12-19/lab-138/qwen42048-grades.json) retained dispatch and supplies and gained orchard and antenna. The grader rejected unsupported constructs in exchange, packing, tollway and broadcast. Manual inspection found counterexamples for the first three. Exchange sells too early on prices of one, two and five with no fee. Packing reads the wrong subset for a single item of weight one. Tollway lets both gates be free on tolls of three and four with a step limit of one.

**Grader limitation.** Both Qwen4 broadcast proposals included an exception for a negative budget, outside the specified input domain. As a [separate diagnostic](broadcast.py) on these two reviewed proposals, we confirmed that all tested budgets were nonnegative, removed only the unreachable exception guard on disposable copies and ran the same restricted checks again. The [512 version](../../results/2026-12-19/lab-138/broadcast.json) still failed with a key error. The 2,048 version passed all 162 visible and 2,982 hidden checks. The strict results keep both original proposals unverified. The 4,096 broadcast reply pair matched the 2,048 pair exactly. Reproduce this diagnostic with `python3 -B -m jetson.ista138.broadcast "$parent"` using the private reviewed `qwen4512` and `qwen42048` subdirectories.

## Hard projects

| Thinking limit per request | Qwen4 first pass | Qwen4 request seconds | ISTA first pass | ISTA request seconds |
| ---: | ---: | ---: | ---: | ---: |
| 512 | 0/3 | 175.99 | 0/3 | 122.12 |
| 1,024 | 0/3 | 243.62 | 0/3 | 196.27 |
| 2,048 | 0/3 | 355.72 | 1/3 | 233.90 |
| 4,096 | 0/3 | 543.07 | 2/3 | 366.91 |

Request seconds sum the time for all three projects. Qwen4 used six requests, ISTA three. At 1,024 ISTA rejected a malformed exchange patch. Qwen4 exchange passed 206 of 207 visible checks at that budget but only 963 of 1,976 hidden caller checks. Qwen4 delivered all six edits at 4,096. Its three downstream solutions used unsupported constructs. Manual inspection also found logic errors. Exchange stops at the first positive purchase price, packing reads the wrong subset, and tollway tries to compare a number with a missing value at the first landing.

## Supervised results

The [2,048-token first attempts](../../results/2026-12-19/lab-138/ista2048-grades.json) needed [two corrections](../../results/2026-12-19/lab-138/retry4096-grades.json). ISTA fixed packing in 49.086 s after seeing an intermediate result check. It changed only the upstream ordering. The original packing answer had already passed every caller check. For tollway, the invalid first pair triggered a new request against the original files. The replacement solved the coupon logic in 152.925 s. Together these reached **9/9 including 3/3 hard**, with 1,622 visible and 31,373 hidden checks passing on the final pairs. The 11 requests took 846.655 s with another 2.097 s for recorded checks.

Starting at 4,096, only packing needed correction. The same original inputs, proposal, diagnostic and correction request were verified byte for byte. Charging that same measured correction once gives **9/9 in 10 requests** and 828.719 s of request time. The two policies share one correction and therefore do not count as independent wins. Neither result changes the first-pass scores. The experiment left both workstation harnesses and their reply limits unchanged.

## Device checks

All 92 cold requests across 11 sessions ended without a reply cutoff. Minimum observed available RAM was 1,389 MiB and maximum temperature was 48.25 °C. Each session restored the awake 32K boost72 owner and r88, released the experiment lock, closed the trial port and passed browser, authenticated editor and two access denial checks. An SSH timeout before staging the correction bundle was retried before its launch. No model, library or service changes were installed.
