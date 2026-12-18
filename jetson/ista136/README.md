# Round 136 · An independent ISTA workstation harness

Preserve the original Qwen4 request and project behavior. Select the dedicated ISTA harness with either ISTA model. The [previous exact-pair study](../ista135/README.md) supplied three short files. Does the approach survive larger packages and caller dependencies?

## Before inference

Use four [frozen synthetic projects](../../quality/ista136/README.md), then two untouched confirmation projects if a candidate qualifies. Each has two defective Python functions, surrounding code to preserve and multiple supporting files. Use explicit paths. Require both reviewed patches to apply in scope, both independent module checks and the original caller to pass. Reject partial solutions, edits to other files and missing or unusable responses. No retries or executable model output. Review each proposed change and use only the restricted Mac grader.

Test whether removing the old per-file cuts when all selected text fits the same 20,000-byte total preserves correctness. Start with the previous 7,500/4,000-byte excerpt limits applied to the paired prompt. Label partial excerpts honestly. Compare complete files with the same original request, exact two-edit format, greedy sampler, zero presence penalty, 512 thinking tokens, 1,024 total generated tokens, cold cache, 32,768-token context, batch 512 and two long checkpoints. Alternate AB and BA by project. Require at least three of four, no lost baseline solves and both unseen confirmations for automatic use. Check the older prompts offline. Keep the 8K guard and opt out of pairs for explicit Off or specialist overrides. If a candidate fails, keep the original one-edit workflow available and test a separate revision before adoption. One pass per task measures functional behavior and descriptive times only.

Follow [the device procedure](../../AGENTS.md#run-jetson-experiments-safely) and [recovery guide](../../ista/BASELINE.md). Use fresh private directories and one detached workload on a verified idle device. Check dispatch, guard and restoration after every stage. Require at least 1,300 MiB observed and below 75 °C, with the standard one-second stop at 1,200 MiB or 75 °C. Keep the installed weights, router, owner profile and gateway configuration intact.

## Workstation replay

After the independent trial, use the [bundled SSH peer](client.py) to check that the active workstation can deliver a coordinated repair at 8K, resize to 32K, deliver the same request there and return to Qwen4. Repeat the first complete-file development case, freight, as a delivery check. Require an applicable pair and a passing restricted grade on each profile. Compare the 32K hash with the cold trial. Treat an 8K pass as a smoke check only. Withhold a failing profile from automatic use and retain single-file work. Verify the guard at both sizes and the original installation after return. These repeats do not increase the project count.

## Reproduce the study

1. Run the `quality/ista136` and `jetson/ista136` unittest suites. [The tests](test_study.py) check the actual terminal requests, all ten earlier paired prompts, trial order and evidence binding. Keep the Mac grader separate.
2. Use `umask 077` and `python3 -B -m jetson.ista136.bundle "$new" screen` to render only the frozen inputs in a new private folder. Copy the bundle into a new private directory on the verified idle Jetson. Verify its hashes. Start `nohup bash run >trial.log 2>&1 </dev/null &` from there. Wait for zero exit, a restoration receipt, and independent checks of the original model and gateway. Repeat with `confirm` only after the screen passes. Use `workstation` for the peer replay.
3. Use a separate private scratch directory per stage. Collect the JSON lines as `$stage.jsonl` plus the private proposals. Run `python3 -B -m jetson.ista136.review "$scratch" "$stage"` and inspect both edits. After review, repeat with `--approve-reviewed DIGEST` using the displayed digest. Store only verified JSON receipts and the resulting `$stage-grades.json` in the evidence directory. A changed answer invalidates the digest.
4. Recompute the [summary](../../results/2026-12-19/lab-136/summary.json) with `python3 -B -m jetson.ista136.report`. Generation rates use total generated tokens divided by summed generation seconds. Request times include token counting, prompt processing and generation. The fixes per hour estimate adds local application and grading time. It excludes setup, human review, transfers, model changes and restoration.

## Development results

| Context sent | First-pass solves | Complete pairs | Input tokens | Total request time | Generation tokens/s |
| --- | ---: | ---: | ---: | ---: | ---: |
| One shortened supporting file | 2/4 | 4/4 | 3,493–3,510 | 143.61 s | 35.26 |
| Six complete files | 3/4 | 4/4 | 3,599–3,616 | 148.20 s | 34.03 |

Both versions solved freight and royalties. With excerpts, the outage penalty calculation omitted the higher rate. The complete-file prompt fixed that error. Both failed courier. The full version omitted the final travel day and passed 290 of 1,137 caller checks. The excerpt version passed 855. Neither solved the whole project. This shows why a clean patch and a correct first module are insufficient. All eight replies finished normally. Minimum available memory was 1,409 MiB and peak temperature was 47.843 °C.

## Second trial declared after confirmation

The first complete-file instruction passed invoices and failed metering. An unsupported exception blocked the restricted grader. Inspection also found that the next sliding sum depended on the best prior result. For width two and deltas 9, 1, 1, 9, that update returns 18 instead of 10. Keep the failed result. The two tasks now join the development set.

For pairs with multiple supporting files, change only the instruction. Ask for the simplest direct implementation, avoid extra validation and check an edge case through both functions. Hypothesis is that this reduces mistakes in state updates and end conditions. Preserve the three-file instruction, sampler, 32K context, exact edits and cold limits. Repeat all six complete requests and require at least five solves including all four earlier successes, no cutoffs and no more than 10% extra request time. Require two more unseen successes before selecting this version automatically. Otherwise keep paired edits explicit, report all failures and keep the one-edit fallback. Keep hardware, guard, review, restricted scoring and restoration unchanged. Use the selected candidate for the workstation replay.

### Result on the same six projects

| ISTA 32K | First-pass solves | Complete pairs | Cutoffs | Total request time | Generation tokens/s |
| --- | ---: | ---: | ---: | ---: | ---: |
| Initial full files, including the two confirmation requests | 4/6 | 6/6 | 0 | 225.20 s | 34.07 |
| Direct implementation and edge-case check | 5/6 | 5/6 | 0 | 221.83 s | 35.05 |

The [revision](../../results/2026-12-19/lab-136/trace-grades.json) retained freight, outages, royalties and invoices. It corrected metering by updating a running window sum independently of the maximum. The remaining courier proposal repeated the closing marker in both edits. The parser rejected it. Inspection also found the final-day issue again. Keep the failure and the strict parser. The revision improved solves at similar latency on these repeated development cases. No new speed comparison or inference change follows from these timings.

Run the `trace` bundle after the original `screen` and `confirm` stages. Use `python3 -B -c 'from jetson.ista136.report import revision; print(revision()["revision"])'` to check the advancement criteria before rendering the `fresh` bundle. Keep both held projects separate from the six replays. Use `workstation` last.

## Fresh results and decision

Both [new projects](../../quality/ista136/README.md#separate-confirmation-after-the-first-six-projects) delivered applicable edits on the first attempt. Helpdesk passed. Ferry preserved the order of the booking groups but matched adjacent sizes after sorting largest first. For sizes 4, 3, 2, 1 and capacity 5 that strategy needs three departures. Pairing 4 with 1 and 3 with 2 needs only two. The proposal passed 1,256 of 1,364 policy checks and 1,083 of 1,093 caller checks. The [independent score](../../results/2026-12-19/lab-136/fresh-grades.json) is **1/2**, below the two-solve requirement. Together the fresh requests took 74.80 s, including prompt processing, with 34.00 generation tokens/s. Both stopped normally.

The [workstation](../../ga1a_os/PROJECT.md#working-across-files-with-ista) selects the dedicated ISTA harness only after a confirmed model change. Keep the revised instruction for explicit experiments with two edit targets and multiple supporting files. Users opt in with `/pair` or confirm the offer for a precisely named pair. Declining the offer sends nothing. Preserve the three-file request from Round 135, independent file approvals, the single-edit fallback and the original Qwen4 harness.

This is a small synthetic study of repairs in packages with a common layout. The harness received six named files, about 3,700 input tokens, in a 32K slot. It did not have to discover the targets, edit more than two files or run a real application. There was no matched Qwen4 trial here. A passing diff or broad test coverage can still conceal a wrong solution. Future tests should vary project structure and check whether user-supplied caller failures help a bounded correction.

## Workstation result

The [same peer bundled in the launcher](../../results/2026-12-19/lab-136/workstation.jsonl) delivered two different freight proposals. The [reviewed edits](../../results/2026-12-19/lab-136/workstation-grades.json) both passed all 2,914 checks. The 32K reply matched the revised trial exactly. One 8K request took 38.274 s and one 32K request took 35.661 s. These are delivery checks. Only 32K saw all eight projects. Across all five sessions the minimum observed available memory was 1,397 MiB and maximum temperature 48.156 °C. After each session the original awake boost72 32K profile, r88 library, service, browser, authenticated editor and two access denials were verified.
