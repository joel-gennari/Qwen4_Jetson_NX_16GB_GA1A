# Round 135 · Paired ISTA project edits

Can [short repair tuning](../ista134/README.md) help when the model has to repair two modules that feed one caller? Keep the real project prompt, selected specialist, three complete file excerpts and exact one-edit format. Compare the project presence penalty of 1.5 with 0.0, which also selects the existing short split schedule on the verified Round 134 router. Treat those as one previously qualified profile. No changes to the model, server, defaults or file permissions.

Freeze the [six synthetic projects](../../quality/ista135/README.md) before inference. For each, ask once per file from the same original snapshot in two independent empty histories. This isolates coordination from tool feedback. Both requests contain both contracts, all files and the same example. Neither request sees another proposal. Always attempt both. Alternate AB and BA across projects. Both arms use one 32,768-token slot, greedy decoding, 512 thinking tokens within 1,024 generated per edit, no reuse and no retries. Keep dispatch and safety checks from Round 134.

Require both edits to finish, match the requested file and apply via the workstation parser on disposable copies. Review proposed changes before applying. Verify backups and unchanged caller, then grade only reviewed synthetic functions with the restricted Mac grader. Require every independent module and integrated caller check. Count a project once, including failures. Report delivery, cutoffs, solves, elapsed requests and verification separately. No credit for partial fixes.

A candidate needs at least five of six, a strict gain without losing a current solve, no more cutoffs and at most 5% extra total request time to justify independent confirmation. Never select edits by hidden scores. A failed screen stays isolated. Reserve a separate new bank before changing project defaults. Preserve normal chat and the 32K configuration. Use [preflight and restoration](../../ista/BASELINE.md) on an idle board only, a detached run in a new private folder, the one-second 1,200 MiB / 75 °C guard and at least 1,300 MiB observed headroom. Restore the owner even if a check fails.

## Original Qwen4 comparison

Before reviewing proposals, add a separate matched reference for the owner's question about intelligence and speed. Hypothesis is that ISTA solves more projects at modest extra cost. Reuse the 12 original project requests, penalty 1.5, matching thinking and generation limits. Use the [boost72](../boost72.sha256) 32K package, standard 1,024 batch, IQ1_M with IQ4_NL table and the pinned isolated r6 router. This is a package comparison. Report ties and losses as well as gains, raw generation tokens divided by summed generation seconds and total request time. One pass is descriptive. Avoid sustained speed claims. Make no deployment changes. Require the same safety, grading and rollback checks as above.

## One coordinated proposal

As a separate development test on these same six tasks, ask for both exact edits together. The hypothesis is that one shared reasoning pass can keep both functions consistent and save time. Use the same ISTA repair settings, 512 thinking tokens within 1,024 total for the entire pair. Replace the single-file direction with a two-edit direction using the same syntax, in fixed order. Retain all files and requirements. Require two complete literal edits with no extra prose. Reject the pair if either target, boundary or source is wrong. Keep the separate grading rules and discard both disposable files on failure. Advance to fresh testing only with at least five projects, no loss of any project solved by either separate ISTA approach and at least 20% less pooled request time than the quicker separate approach. No per-project selection. Keep this experiment outside the interactive client and retain separate approvals there.

### Complete-file diagnostic

An interim review of the first 16 delivered replies found four requests to read a file already present in full. Under the existing workstation rules, this supplies no new text and cannot deliver an edit. Keep those failures. Before starting the coordinated trial, add a paired diagnostic changing just the read instruction of the frozen joint prompt. State that the three files are complete and request the edits directly. Alternate order by project. Keep the original joint run and judge each separately against the same criteria. This scope requires complete approved inputs and a known exact pair of targets. Keep the ordinary read option for partial context. This is a development comparison on used tasks.

### Full function delivery

One separate repair returned Python directly instead of an edit block. Before any joint inference, add a third coordinated arm after each of the two exact-edit attempts, always cold and with no access to the other proposals. Change only the output contract of the complete-input prompt. Ask for both full functions in order. Accept plain Python or one Python fence, exactly two unchanged signatures and no other statements. For these one-function files only, the lab host can construct both complete replacement blocks unambiguously. Require literal source matches, backups and the same restricted checks. Keep the same advancement threshold. This tests the cost of asking the model to copy the broken code as well as proposing the fix. It cannot establish that replacing a general source file is safe.

## Reproduction

Use `python3 -B -m unittest discover -s quality/ista135` and `python3 -B -m unittest discover -s jetson/ista135` on the Mac. The [bundle](bundle.py) renders the real workstation prompt on a disposable copy. The automatic specialist did not match any of these requests. Explicit paths put the requested target first. These small snippets use the normal history-first layout.

For each stage choose a new directory outside the checkout. Use `umask 077` and `python3 -B -m jetson.ista135.bundle "$new"` with the option below. Transfer only the generated files into a fresh private directory under the reference runtime. Verify their hashes. Keep the grader and hidden checks on the Mac.

| Label | Bundle option | Requests | Runtime |
| --- | --- | ---: | --- |
| paired | none | 24 | [Alternating ISTA project and repair](study.py) |
| iq1 | `--iq1` | 12 | [Isolated boost72](reference.py) |
| joint | `--joint` | 18 | [Coordinated ISTA](study.py) |
| confirm | `--confirm` | 4 | [Fresh check](../../quality/ista135/README.md#independent-confirmation) only if a method qualifies |
| matched | `--confirm --iq1` | 4 | Same selected inputs, [IQ1_M](reference.py) |

After [the idle checks](../../AGENTS.md#run-jetson-experiments-safely), run `nohup bash run >trial.log 2>&1 </dev/null &` once per directory. Wait for a zero exit, restoration receipt and independent verification of the owner before any new stage. Verify dispatch, loaded libraries and telemetry. Store only the JSON measurement rows as `$label.jsonl` with the numbered private proposals in a separate private Mac scratch directory per stage.

1. Inspect every proposal with `python3 -B -m jetson.ista135.review "$scratch" "$label"`. The [review command](review.py) shows the revised functions or malformed responses. Review the two changes relative to their original fixtures. Treat all text as untrusted.
2. Only after review, repeat with `--approve-reviewed DIGEST` using the printed receipt digest. The command checks all proposal hashes. Each complete pair gets a disposable working copy. Backups use a private disposable home. The host checks the resulting files through the restricted grader. No model-selected paths, commands or imports run.
3. Before the confirmation stage, store the three earlier verified receipts and grades in the evidence directory. The confirmation bundle recomputes the eligibility decision and exports only the selected prompts.
4. Store only the verified grade rows as `$label-grades.json` next to the public measurements. Run `python3 -B -m jetson.ista135.report` to reconcile ordered prompts, sampler settings, counts, answer hashes, grades and elapsed times. The [summary](../../results/2026-12-18/lab-135/summary.json) excludes model loading, human review and file transfer. Fixes per hour includes measured request time, application and restricted checking. It is a small-workload estimate.

## Six-project development results

Each row covers the same six [synthetic pipelines](../../quality/ista135/README.md). A pair counts as applied only after both replacements matched the reviewed files. A solve additionally requires both module checks and the fixed caller to pass. There were no generation cutoffs.

| 32K package and method | Calls | Applied pairs | Projects solved | Request seconds | Verification seconds | Generation tokens/s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| IQ1_M, separate edits | 12 | 6 | 5/6 | 172.18 | 2.93 | 43.60 |
| ISTA, separate edits | 12 | 3 | 1/6 | 230.77 | 6.28 | 32.85 |
| ISTA, separate edits with repair tuning | 12 | 3 | 3/6 | 209.14 | 1.33 | 36.50 |
| ISTA, two edits together | 6 | 4 | 3/6 | 126.84 | 4.43 | 37.10 |
| **ISTA, two edits with complete files** | **6** | **6** | **6/6** | **132.93** | **0.72** | **39.40** |
| ISTA, two complete functions | 6 | 6 | 5/6 | 130.84 | 0.72 | 36.57 |

The [coordinated runs](../../results/2026-12-18/lab-135/joint.jsonl) used the same files, zero penalty, 512 thinking tokens and 1,024 total tokens per project. The strongest prompt paired two literal SEARCH/REPLACE blocks in file order with a statement that all three files were complete. It passed all 15,807 checks and took 36.4% less request time than the faster separate ISTA run. It needed one call per project. That comparison changes the work requested, so it cannot establish a faster engine.

With the usual invitation to read more files, two joint replies requested duplicate reads and the clock solution hit the grader's resource limit. Full function delivery [failed three checks](../../results/2026-12-18/lab-135/joint-grades.json) on an empty calendar by counting one continuous run twice. Only the complete-file exact pair qualified. Counting partial checks would make the latter mistake nearly invisible.

## What happened to separate proposals

The [standard ISTA settings](../../results/2026-12-18/lab-135/paired-grades.json) delivered eight usable edits out of 12. Three requests asked to read a file already supplied in full and one asked to search for a supplied symbol. These are missed edits under the one-attempt rule. The paired changes for the robot path passed. The seat calculation skipped valid starts by advancing a whole block after a collision. The clock calculation looped when there were no occupied hours. The sandbox stopped it at the resource limit.

The short-repair settings delivered nine usable edits. Two replies requested another read and one gave a bare function instead of the required patch. All three complete pairs passed, including the corrected clock calculation. This retained the robot solve and added the sensor and clock projects. It fell short of the five-project threshold. The [paired run](../../results/2026-12-18/lab-135/paired.jsonl) recorded no cutoffs. We made no extra calls in response to requests for tools and never passed one attempt to another.

The [original IQ1_M package](../../results/2026-12-18/lab-135/iq1.jsonl) generated 6,414 tokens and delivered all 12 exact replacements. [Five projects passed](../../results/2026-12-18/lab-135/iq1-grades.json). Its idle-time calculation examined only 25 hours, missing some stretches spanning midnight. That failed 45 independent module checks and 37 caller checks. The project prompts were identical to both separate ISTA runs. This comparison uses explicitly supplied files and a single example per project, with no prior conversation. It does not test file discovery, long prompts, importing modules or a running application.

## Matched confirmation protocol

The complete-file exact pair was the only qualifying approach. Before sending any of the four new projects, freeze an additional IQ1_M reference to answer the owner's model comparison question. Run both packages on the same four confirmation prompts, same order, zero presence penalty, 512 thinking and 1,024 total per project, one attempt per model. Only the selected method may run. Keep the absolute four-of-four criterion for ISTA. Compare paired project outcomes without claiming a general lead. Use the same isolated 32K control and rollback as before. Do not use the confirmation answers for tuning.

## Fresh results

The [four confirmation projects](../../quality/ista135/README.md#independent-confirmation) used identical rendered prompts, input token counts, thinking budgets and penalties on both models. Each package returned eight applicable edits with no cutoffs. The [recomputed summary](../../results/2026-12-18/lab-135/summary.json) keeps these projects separate from the six used to select the prompt.

| Package | First-pass projects | Passed checks | Request seconds | Generation tokens/s | Seconds per project |
| --- | ---: | ---: | ---: | ---: | ---: |
| [ISTA IQ2_S](../../results/2026-12-18/lab-135/confirm-grades.json) | **4/4** | 10,846/10,846 | 79.83 | 36.66 | 19.96 |
| [Original IQ1_M](../../results/2026-12-18/lab-135/matched-grades.json) | 3/4 | 10,375/10,846 | 66.62 | 48.88 | 16.65 |

The difference was directory traversal. IQ1_M used a longest common subsequence, counting matching directory names after paths diverged. For example, moving from `a/b` to `c/b` takes four moves through the root. Matching the two unrelated `b` names would give two. ISTA used the shared prefix. Both models solved the stock, race and timecard tasks.

The [ISTA run](../../results/2026-12-18/lab-135/confirm.jsonl) generated 2,456 tokens and the [IQ1_M run](../../results/2026-12-18/lab-135/matched.jsonl) generated 2,839. On these four requests, ISTA took 3.30 seconds longer per project on average. This small comparison supports testing complete-file coordination further. It does not establish a general coding advantage. In particular, an ordinary turn may still need more context or an additional file.

All five guarded stages restored the attached service. Minimum sampled available memory was 1,600 MiB and peak temperature was 48.812 °C. Keep the original default, 32K profiles and workstation permission checks. The user must still review and approve each individual edit. Before considering a paired command, test larger projects, incomplete excerpts and a file changing between approvals.
