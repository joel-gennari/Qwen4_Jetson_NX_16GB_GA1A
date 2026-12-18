# Round 137 · Independent checks and one targeted ISTA correction

## Before inference

Hypothesis: one retry after a specific observable failure improves the [larger paired workflow](../ista136/README.md) without touching a clean solution. Keep Qwen4 and the original ISTA request unchanged. No execution of user projects. Use only reviewed synthetic functions and the restricted Mac grader on disposable copies. Freeze inputs, visible verification cases and hidden scores before any fresh request. Do not feed back hidden grades or use them to choose between answers.

1. Revisit the two previous misses as diagnostics. For courier, reject the malformed proposal and ask for a fresh pair with correct markers. For ferry, use a separately reasoned failing example and ask for one corrected edit while preserving the other proposal. Keep these replays outside fresh counts.
2. Run the original first request on four development and two held-out projects with explicit targets and supporting files. Freeze the correction policy before examining first answers. Assess both sets separately. No tuning on held results.
3. Reject a cutoff, invalid pair, or invalid Python before saving. Retry these once against the original files. For a visible caller failure show the rejected proposal and one visible diagnostic, request one replacement against the original, and retain the other proposal. Compare the same retry without the specific caller diagnostic as a separate control. Do not retry visible passes. Recheck the entire pair. No further attempts. If the correction fails visible checks, withhold it. Grade both modules, unchanged neighbors and the caller independently. Count an end-to-end solve only on a complete passing pair. Report false positives and any loss including verification refusals. Keep the original attempt, time all calls and separate verification cost.
4. Seek a net gain, zero lost solves and at least one new correction on the held-out projects before considering automatic correction. Keep interactive recovery supervised even on a win. If a method fails, preserve the baseline and keep any unsupported strategy in the lab. No speed claims from single passes.

Use [idle checks and recovery](../../ista/BASELINE.md) with only one private detached workload, verified Round 134 router, 32,768 context, batch 512, two checkpoints, no prompt reuse, greedy decoding, zero presence penalty and 512 thinking within 1,024 total per request. Require at least 1,300 MiB observed and below 75 °C with the standard one-second guard. Restore boost72 and verify the gateway after each stage. Keep raw answers, checks and private scratch material outside Git.

## Reproduction

Run the `quality/ista137` and `jetson/ista137` unittest suites, plus `python3 -B -m unittest ga1a_os.test_ista_correction ga1a_os.test_ista_harness ga1a_os.test_model_selection ga1a_os.test_unified`. The local tests compare the [new first prompts](bundle.py) with the previous workstation renderer. Only the private synthetic grader uses execution, on reviewed functions in the restricted Mac worker.

1. Use `umask 077` and a new private directory outside Git for each bundle. For the optional historical diagnostic, keep the reviewed Round 136 courier and ferry replies locally as `courier.private` and `ferry.private` in one private source folder. Their digests must match the previous trace and fresh records. They are deliberately absent from Git.
2. Use `python3 -B -m jetson.ista137.bundle "$new" first` to render the six original proposals. For `diagnostic` and `retry`, append the private source folder as the final argument. The retry source is the reviewed first-stage scratch directory. The [workload](../ista136/study.py) receives only its rendered requests and pinned runtime helpers. Keep hidden checks, reference solutions and the verifier on the Mac.
3. After the idle checks, copy to a fresh private directory under the reference runtime and verify all file hashes. Launch `nohup bash run >trial.log 2>&1 </dev/null &` there. Wait for zero exit and restoration. Verify the profile, hashes, library maps, 32K awake status, SSH, released lock, closed trial port, gateway and authentication checks before the next stage.
4. Copy only JSON receipt lines into `$scratch/$stage.jsonl` and the numbered private replies into the same new scratch folder. Inspect the two edits with `python3 -B -m jetson.ista137.review "$scratch" "$stage"`. For the two dependent stages append `--source "$source"`. Review both changes as untrusted text before repeating with `--approve-reviewed DIGEST`. Save its output as `$scratch/$stage-grades.json`. The review binds the answers to receipts, matches prompt hashes and applies literal changes to disposable copies. Each stage fixes visible decisions before the hidden grader runs. Only `failures.private` drives retry selection.
5. Keep public JSON measurements and grades only. Run `python3 -B -m jetson.ista137.report` to reconstruct the [decision](../../results/2026-12-19/lab-137/summary.json). Receipts and hashes allow the public replay to check retry eligibility, first-answer identity, feedback identity and score accounting. Regenerating dependent prompts needs the corresponding private replies. For a local replay of the reviewed ferry correction use `python3 -B -m jetson.ista137.replay "$prior" "$diagnostic_scratch"`.

The first, generic retry and targeted retry columns each include the same first calls. Count a shared regeneration after a delivery failure only once within each policy. Include each policy’s request, local verification and separate hidden scoring time in fixes per hour. Exclude human inspection, transfers, installation, loading and restoration. Report cold generation throughput from total generated tokens divided by total generation time.

## Historical diagnostics

Both [ferry attempts](../../results/2026-12-19/lab-137/diagnostic-grades.json) kept the original grouping function. A generic rejection produced an extra helper outside the single-function contract. Giving a failing four-group input with expected and observed departures produced a correct solution in 36.295 seconds. All 2,965 checks passed. The [workstation replay](replay.py) sent the same prompt and saved identical results before and after the initial save. The courier regeneration delivered a valid pair but dropped an unfinished day when processing an oversized journey. It passed 777 of 1,137 caller checks and failed overall. These are used examples.

## Second experiment after the six-example miss

All six initial proposals passed the six visible checks per project. Independent scoring gave 4/6. The first comparison therefore made zero correction requests, including zero on held cases. Freeze this result. Treat the original six as development data from here on.

Hypothesis: systematically enumerating small independent caller inputs will catch boundary and nontermination defects missed by six curated examples. Keep original proposals, prompt, retry policy, sampler and hidden scores. In addition to the original visible checks, cross a separate three-row alphabet with itself for lengths one to three and each declared setting. Exclude earlier visible and example row sequences. Require these raw inputs to be disjoint from hidden caller and ingestion inputs. Use a bounded search for one reproducible timeout or wrong visible result. No hidden inputs or output values enter the retry. A corrected pair must pass both the curated and expanded visible checks plus the independent hidden checks. One correction per rejection. Compare to the same generic control. Include the extra verifier time and report lost solves.

Separately, freeze three harder unseen packages and longer hidden inputs before first inference. Use the same direct and correction settings. Keep development and new results separate. Seek a strict gain on unseen tasks without losing any prior solve. Keep behavioral execution in the restricted synthetic lab and all interactive corrections opt-in. If no visible failure occurs, count zero retries. Never reward a strategy with the best hidden score per task.

### Expanded replay

Validate both [grid manifests](../../quality/ista137/README.md#expanded-caller-verification) locally. Replay `first.jsonl` with the same reviewed first answers in a separate scratch folder using `grid` as the review stage. This stage reuses the six first requests. Keep `grid-grades.json` separately. Run `repair` with this new source directory, then `challenge` with no source and `final` using the challenge directory if any visible failures occur. The private stage directories contain model replies and diagnostics. Only the approved synthetic prompts and the selected failure messages travel to the device.

### Original six results

All six first attempts produced two applicable edits. They passed the 36 curated checks. Hidden checks accepted dispatch, ledger, supplies and broadcast. Orchard failed on single-entry selections where a negative index reused the same table row. Antenna could stall when the search bounds were adjacent. The original visible policy solved **4/6**, with 2/4 development and 2/2 held, in 232.406 seconds of requests. No retry was eligible. Do not count this as evidence that the original correction policy improved the held cases.

The [expanded check](../../results/2026-12-19/lab-137/grid-grades.json) rejected both incorrect first attempts while passing all four correct ones. It found a one-row harvest producing four instead of two and reproduced a resource limit on two adjacent sites. A timeout stops the worker for the whole batch. The verification step took 5.61 seconds for the six pairs, including finding the timeout witness, against 0.45 seconds for the curated check. Treat these six as development results for the expanded check.

### Correcting the two detected failures

| Policy on the same six projects | Requests | Solved | Request time | With verification and hidden scoring | Estimated fixes/hour |
| --- | ---: | ---: | ---: | ---: | ---: |
| First attempt, expanded checks | 6 | 4/6 | 232.41 s | 243.38 s | 59.17 |
| One generic retry on failure | 8 | 4/6 | 303.53 s | 314.70 s | 45.76 |
| One targeted retry on failure | 8 | 6/6 | 306.14 s | 317.46 s | 68.04 |

The [targeted proposals](../../results/2026-12-19/lab-137/repair-grades.json) fixed orchard’s base case and changed antenna’s midpoint calculation so the search advanced. Both kept the original first module. All 18,262 hidden checks passed across the six final proposals. The generic orchard retry ignored the selection limit. The generic antenna retry repeated the rejected implementation and was refused as a non-change, included under format failures. The two targeted retries took 73.731 s of additional model time. This is development evidence for the expanded verifier. Neither retry policy establishes a decoding speed improvement.

## Component diagnostic after seeing the three new first attempts

All three deliveries passed syntax. Exchange and tollway failed visible checks. Packing passed all 162 visible caller checks and all hidden caller checks while violating the first module’s ordering contract. This is a miss for caller-only verification. Freeze that result. Tollway’s original visible feedback also discarded the exception type.

As a separate development diagnostic, check the intermediate list against the same visible grid before checking the caller. For an exception from a visible input, retain the exception type, input and expected result. Keep the same first replies, original files, budgets and one correction per rejected project. Make new calls only where feedback differs, reuse the identical exchange call, and never correct a correction. Require both component and caller success plus a separate hidden grade. Use no hidden evidence in requests. This diagnostic cannot promote an automatic policy.

For the component diagnostic, review the same `challenge.jsonl` and proposals as `component` in a separate private folder. Keep the original `challenge-grades.json` there to identify unchanged feedback. In another scratch folder review `final.jsonl` and its proposals as `recheck`, with the same original challenge source. This adds intermediate verification to the already measured exchange reply. Render `focused` from the component folder for the two changed diagnostics only. Keep the grades of all stages even when a caller check missed a defect. The [report](report.py) binds selection to the original and diagnostic hashes.

## Independent reconstruction diagnostic

The predeclared caller-only comparison on the harder projects stayed at 0/3. Test one further alternative on the same three used first proposals, fixed before examining component correction results. Given the independent component check, focus on the first module if its intermediate list fails, otherwise the second. Show all original sources and the preserved sibling edit, but omit the rejected implementation of the failing edit. Ask for a fresh derivation and an exact replacement against the original. Preserve the component diagnostic, sampler, context, deadlines and one attempt per rejected first proposal. Recheck both visible layers and all hidden grades. Compare this single strategy across all three. Never choose a different answer per task from hidden outcomes. This is exploratory. Keep it out of automatic routing and retain the original model and rollback.

The `rebuild` stage uses the same private source directory as `focused`. Keep the original request, all six inputs, the verified failure, and only the companion proposal. Record which target was requested. Accept exactly one replacement for that target. Treat it as a separate three-project development policy. Only compare the strategies as a whole.

## Three unseen projects

The harder [three-project confirmation](../../quality/ista137/README.md#fresh-challenge-for-the-expanded-verifier) scored **0/3** at first and **0/3** after either generic or targeted caller feedback. The initial requests took 122.27 seconds and the targeted policy used 200.61 seconds in total. All five replies in that policy delivered patches. Exchange still allowed a sale without buying first. Tollway still raised an index error at the finish position. The caller accepted the packing patch despite an intermediate ordering defect. Every hidden caller check passed on that project, but only 323 of 511 direct first-module checks passed. Keep this result separate from subsequent diagnostics. The automatic correction gate failed.

## What checking one module changed

The [intermediate checks](../../results/2026-12-19/lab-137/component-grades.json) added 45 visible cases per project. Fourteen exposed the packing defect. The first module sorted weights by value when the contract required code order. The final calculation hid the difference. Given a concrete mismatch, ISTA corrected that module and retained its companion. Packing passed all 207 visible and 3,403 hidden checks. Exchange still failed and the revised tollway edit failed the format check.

| Policy on the harder projects | Solved | Model request time including first attempts |
| --- | ---: | ---: |
| First attempt | 0/3 | 122.266 s |
| Generic retry | 0/3 | 200.947 s |
| Targeted caller feedback | 0/3 | 200.612 s |
| Later replay with intermediate checks | 1/3 | 235.024 s |
| Later replay rebuilding the failing edit | 1/3 | 235.708 s |

[Reconstruction](../../results/2026-12-19/lab-137/rebuild-grades.json) also fixed only packing. It stopped the tollway exception but still computed the wrong fare. Neither replay provides independent confirmation. Leave reconstruction in the lab. All nine projects are used. The supplied paths and independent reference calculations limit what this measures about unfamiliar repositories.

In [the workstation](../../ga1a_os/PROJECT.md#correct-a-failed-pair), the user supplies a failed check and reviews one correction. The client checks syntax locally and never executes project code. Behavioral tests here used reviewed synthetic functions only. The original Qwen4 harness remains separate.

Seven guarded runs completed 25 cold requests at 32K with no cutoffs. Minimum sampled available memory was 1,405 MiB and peak temperature was 48.281 °C. After each run we verified restoration of the original awake boost72 service, router, gateway and access controls. See the [recomputed report](../../results/2026-12-19/lab-137/summary.json).
