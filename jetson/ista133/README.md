# Round 133 · ISTA 32K prompt processing and reuse

## Decision rules

Start from [Round 132](../ista132/README.md). Keep the 32,768-token slot, IQ2_S model, CPU mappings of three expert layers, full precision cache, BF16 table, Q8 DFlash2 depth four, 512 thinking tokens and 1,024 total reply allowance. No quantization, truncation, hidden answer choice, summary or change to specialist wording. The performance target is elapsed time to a correct response.

1. Run the complete 20-task [specialist repair regression](../../quality/ista131/README.md) on the current 32K configuration, cold per task. Review complete functions and score with the same restricted local grader. All these problems are used. Keep grades, hidden cases and references off the Jetson. A solve requires the example and every helper and caller check with no input mutation, cutoff or delivery failure.
2. Test a private [r6 schedule](router.py). Preserve cold 128-token fills on requests of up to 2,048 rendered tokens. Use two in-memory checkpoints for long text, four and 256 tokens from the end, to cover both ordinary replies and a removed one-turn specialist footer. Restore only exact shared tokens with the existing server checks. Keep the idle-slot RAM cache off. Screen batch 256 then 512, proceeding only with at least 1,630 MiB sampled available at 256. Require a fresh extraction, a changed ending, a follow-up with the visible answer and a changed early instruction. Keep startup, dispatch, graph reuse, guard and accounting checks separate.
3. Compare the selected configuration with the original in three alternating pairs (AB, BA, AB). Require all correct answers and lower pooled prompt time for fresh inputs and lower total time for the edit and follow-up. Record prompt work, reused tokens, response time and memory separately. Check the long slot again near the input ceiling and repeat the complete repair regression. Reject any lost verified repair. Keep individual full-window results separate from the paired timings.

Follow the [device procedure](../../AGENTS.md#run-jetson-experiments-safely) and [recovery checklist](../../ista/BASELINE.md). Use a fresh private directory per run. Guard the build and server every second. Stop at 75 °C or below 1,200 MiB. Require 1,300 MiB minimum to retain a profile. Restore the originally attached gateway and boost72 on exit. Keep owners, the old router, the 8K option and all historical evidence intact.

### Frozen long coding questions

The [three new modules](traces.py) separate a helper, its caller and a final print statement with unrelated constants. For each module compare a cold initial answer, a late change to the argument and an additional question in the same chat. Supply the complete changed user turn and actual visible assistant reply for the follow-up. Count only the exact expected decimal answer with a normal stop and a thinking signal. Compute expected digests locally. Never execute generated code. Each side gets the same three questions with no retries. Measure time to a correct result, fresh prompt processing, edit and follow-up latency separately. These questions measure tracing and recall. The 20 standalone repairs provide independent functional checks for the speed comparison.

### Additional workstation comparison

The current [project formatter](../../ga1a_os/project.py) changes an early line whenever approved history grows. Compare the same full messages on the new 32K runtime, alternating history first then files first on one synthetic project and reversing that order on another. Only change the order of the two labelled JSON fields. Make two successive edits near the end of a full file, resetting between arms. The second question gets the prewritten correct state and an approval summary for the first edit regardless of the first model answer. Never run a proposed edit. Use the workstation parser locally and require the exact revised file on all four attempts, lower pooled follow-up time and a reduction in each pair. Reject on any loss. Restrict adoption to long approved edit frames on the verified router. Keep the old formatter for all other work and revert the ordering if the comparison fails.

## Reproduction

Run `python3 -B -m unittest discover -s jetson/ista133` and the [model selection checks](../../AGENTS.md#pick-the-right-entry-point). The [bundle](bundle.py) contains the private runner, exact launcher peer and synthetic requests. It leaves the repair checks and project replacements on the workstation. Use only the prepared reference installation after the external idle checks.

For each stage, use `python3 -B -m jetson.ista133.bundle "$scratch/NAME"` with a new local directory. Copy only its contents into a new owner-only directory under the runtime. The build stage needs the name `ista133`. Never replace an existing build. From each stage directory use `umask 077` and run **one** detached command. Wait for the zero exit file, check the restoration receipt and repeat the independent owner checks after every stage.

```sh
nohup bash run control >trial.log 2>&1 </dev/null &
nohup bash run screen >trial.log 2>&1 </dev/null &
nohup bash run confirm 512 >trial.log 2>&1 </dev/null &
nohup bash run workstation >trial.log 2>&1 </dev/null &
```

The [build](router.py) reuses the [pinned r6 compiler](../prefix87/trial.py) and checks the routing parser. The [trial](trial.py) verifies the live 32K slot, batch sizes, library mappings, scheduler, route, thinking signal, stream completion, rendered input count and cached plus newly processed tokens. The first control preceded the extra proposal and checkpoint counters. They are absent in its records. The private server uses no disk snapshots or idle prompt cache. The signed owner installation stays separate.

Keep server logs and generated text private. Copy the named timing records into `records.jsonl` beside their matching private files. Run `python3 -B -m jetson.ista133.grade "$private"` on the workstation for inspection. After manual review, repeat with `--grade-reviewed` to run the restricted grader. Use the [long repair reviewer](../ista132/review.py) with the project receipt separately. For the [workstation peer](client.py), use the frame records as `projects.jsonl` with `python3 -B -m jetson.ista133.projects "$private"` to check each literal replacement. It never writes a model proposal. Keep only reviewed counts, hashes and timings in Git. Recompute the summary with `python3 -B -m jetson.ista133.report`.

## 18 December · Prompt timing

The private router passed all 33 routing checks. The monitored build had 33 samples, at least 12,177 MiB available and a peak of 45.09 °C. The [screen](../../results/2026-12-18/lab-133/screen.jsonl) used 4,135 input tokens. Batch 256 took 20.11 seconds to process the first prompt, batch 512 took 15.62. Both picked up a changed last code and a changed first code. The opening change reused zero tokens. Minimum available memory fell from 1,726 to 1,475 MiB. Stay at 512 given the margin.

The [paired trials](../../results/2026-12-18/lab-133/confirm.jsonl) used distinct synthetic Python modules with 3,196 to 5,832 rendered tokens. Both profiles got **9/9** correct. Times below are sums over three requests per row and exclude process startup. Prompt processing includes only the time reported by the model for the prompt. Elapsed time includes counting, prompt work, thinking and the visible answer over loopback.

| Request | Original prompt seconds | New prompt seconds | Original elapsed | New elapsed | Reused input tokens |
| --- | ---: | ---: | ---: | ---: | ---: |
| First question | 75.52 | 49.80 | 78.49 s | 52.72 s | 0 / 13,232 |
| Changed last argument | 74.31 | 4.47 | 77.08 s | 7.24 s | 12,464 / 13,232 |
| Follow-up after the edit | 75.07 | 2.45 | 77.94 s | 5.33 s | 13,220 / 13,338 |

Fresh input processing rose from 175.21 to 265.69 tokens/s. These are combined schedule and cache comparisons against the old profile. Generation throughput is a separate metric. All three trace modules are now used.

### Coding regression

The [original 32K profile](../../results/2026-12-18/lab-133/control.jsonl) solved 15/20 in 412.84 seconds. The faster long prompt schedule solved the same 15 in 412.95 seconds on the same short questions. All 20 saved visible answers were byte-identical after stripping surrounding whitespace. Every answer stopped normally. Both used the same 512-token thinking allowance. One pass per problem, no retries. The [restricted grades](../../results/2026-12-18/lab-133/grades.json) cover the example, helper and caller checks. Three answers passed their examples but failed other checks (`stock_batches`, `highlight`, `rain_units`). `dispatch_wait` also failed the example. The grader could not evaluate `migration_order`, so it earns no credit.

The [2K result](../../quality/ista131/README.md) was 19/20. The earlier move to 32K also changed placement and prompt splitting. Only three answers matched that historical run. The 32K setup gained `choose_jobs` and lost five other solves. This comparison cannot isolate a cause. These 20 tasks are regression checks. The results do not establish general coding ability or accuracy across a full 32K of code.

### Long inputs

One [10,795-token repair](../../results/2026-12-18/lab-133/grades.json) with 800 unrelated settings took 53.90 seconds, including 39.38 seconds for input. The visible function differed from [Round 132](../../results/2026-12-18/lab-132/workstation.json). Both passed the example, all 288 helper checks and 95 caller checks.

| 31,721-token recall | [Original elapsed](../../results/2026-12-18/lab-132/capacity.json) | [New elapsed](../../results/2026-12-18/lab-133/confirm.jsonl) | New prompt only | Reused tokens |
| --- | ---: | ---: | ---: | ---: |
| Fresh | 179.10 s | 114.903 s | 113.790 s | 0 |
| Last code changed | 181.65 s | 2.383 s | 1.577 s | 31,465 |
| Repeat after change | — | 1.046 s | 0.238 s | 31,717 |

These are single runs with repeated synthetic configuration entries. The changed code and both unchanged values were correct. The fresh request took 35.8% less time. The earlier profile processed the entire input again on a change. The new schedule can restore only a valid checkpoint on an identical prefix. Edits earlier in the input can still require a full read. The 32,768-token slot reserves 1,024 tokens for generation. A real chat near 31,744 input tokens may have no room for another turn.

The qualification load covered startup, 20 repairs, the long repair and all three recall requests. It had 25 coding routes, four-row verification, 3,726 graph hits, two checkpoint restores, a 49.5 °C peak and at least 1,353 MiB available across 612 one-second samples. Only 53 MiB separated the sampled minimum from the retention threshold. Keep the guard active and avoid increasing the batch again without more headroom.

### Workstation behavior

The [bundled peer](../../results/2026-12-18/lab-133/workstation.jsonl) returned the expected values in all five probes. The first chat took 16.55 seconds. After dropping the one-turn instruction from visible history, the follow-up took 2.88 seconds. A new chat took 16.38 seconds. Switching to project mode took 16.27 seconds. Changing the final project value took 2.91 seconds. These are times for frames on the Jetson, excluding an external network journey and any manual reviews.

Both project orders gave **4/4** exact revised files under the workstation parser. In [two synthetic sequences](projects.py), moving the file field ahead of previous conversation reduced follow-up times from 14.87 to 4.14 seconds and 16.79 to 5.26 seconds. Initial times were 15.13 vs 14.66 and 16.51 vs 16.53. Adopt the order on verified ISTA 32K edit requests when the labelled file field contains at least 4,096 characters. This is a local formatting threshold. The server input count separately determines whether to try reuse. Read-only requests, smaller file fields and other profiles keep their previous order. File selection, checks and approvals are unchanged. Earlier file changes or different instructions can invalidate the checkpoints.

### Decision and rollback

Keep the verified router as an optional extension for the experimental 32K profile. Use `/model ista32` and check for **Exact prefix reuse** in `/status`. A missing router leaves the old **Full replay** profile available. An unexpected hash or linked file fails closed. To roll back, exit ISTA, verify the restored owner and revert the workstation launcher to its previous backup. The original r6 and 8K path, Qwen4 startup, boost72 and r88 remain intact. Keep these traces and edits out of new independent comparisons.
