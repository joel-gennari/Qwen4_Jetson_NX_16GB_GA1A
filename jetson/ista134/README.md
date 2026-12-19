# Round 134 · Recovering short ISTA repairs at 32K

## Decision rules

Compare the [original 2K answers](../../quality/ista131/README.md) and the two [32K controls](../ista133/README.md) using the exact 20 specialist 512 synthetic requests, same order, cold, 1,024 output allowance, Q8 depth four and greedy decoding. Keep answer digests and independently reviewed grades. Grade the example and every hidden helper and caller. Never execute proposals directly. There were five lost solves, one gained and 14 retained. Report individual changes alongside the total. These tasks are all used.

1. **Splitting.** With r6, batch 128 and the same three mapped layers and 32K slot as the Round 133 control, restore the old checkpoint splits by enabling one checkpoint. Test whether this alone restores the lost repairs. Historical r6 clamps the last two offsets to 128 and four tokens. Check the observed first repair against the earlier mapped 8K test.
2. **Placement.** Compare matched 8K CPU and GPU results to isolate placement from window size if needed. Never force the all-GPU model into a 32K allocation below our memory floor.
3. **Adoption.** A candidate must retain every 32K solve and reach at least 19/20, preserve the long profile, pass fresh independent checks and retain long-input speed and reuse before changing defaults. A partial recovery on used examples is diagnostic only.

Follow [the device procedure](../../AGENTS.md#run-jetson-experiments-safely) and [rollback checks](../../ista/BASELINE.md). Use a verified idle owner and detached private bundles. Guard every second at 75 °C and 1,200 MiB. Require 1,300 MiB sampled available to retain a setting. Exit the isolated process, restore the originally attached gateway and boost72 and verify both after each trial.

### Placement comparison

Use the six changed solves only as a diagnostic. In one owner lease start independent 8K servers, both with r6, batch 128 and one checkpoint. Use the same six complete requests in bank order. Change only the layer override. Compare the first arm to the historical 2K hashes and counts, the other to the new 32K split run. Require exact matches before reusing any grade. Verify target GPU allocation differs by approximately 962 MiB. Reserve fresh tasks for a candidate selected without reference to their answers.

### Decoding screen

A repeated identifier or operator is often needed in a repair. Test whether removing the presence penalty helps the current 32K profile reuse code correctly. Change only the per-request penalty from 1.5 to 0. Use the same six changed cases as a development screen, each once. Retain the original benchmark and score successful functions separately from an unsupported operation. Only advance a penalty that can still reach 19 without losing any 32K solve, then count the other 14 cases once each. No selection per task or hidden feedback to the model. Do not change long inputs.

### Independent repair instruction

Also test one instruction asking the model to derive a solution from the requirements before consulting the supplied implementation. A correct-looking example can anchor the model on the old defect. Use the original sampler and the identical specialist message plus the fixed [instruction](bundle.py). Never insert a helper name, answer, hidden test or task-specific hint. Apply the same six-case screen and advancement rule separately. Rank eligible candidates by retained solves, then total solves, then elapsed time. Freeze the winner before using the six unseen cases, and require no fresh loss or increase in total historical request time beyond 2%. A candidate changing only short requests must leave the long request payload byte-identical. If neither advances, keep the control.

## Reproducing the measurements

Run `python3 -B -m unittest discover -s jetson/ista134` and the [independent bank tests](../../quality/ista134/README.md). On the prepared board only, follow the external idle and recovery checks before and after each detached trial. Create a new owner-only bundle per stage on the workstation with `python3 -B -m jetson.ista134.bundle "$scratch/NAME"` and transfer only that directory's contents to its own new private location below the runtime. Keep grader data, responses and synthetic code out of public evidence. From the private directory on the Jetson, use `umask 077` and run one stage at a time.

```sh
nohup bash run split >trial.log 2>&1 </dev/null &
nohup bash run screen >trial.log 2>&1 </dev/null &
```

The first stage uses the original Round 133 collector with only the checkpoint count changed. The second runs the placement comparison followed by two independent short-request changes on the pinned fast 32K configuration. Check the exit file for zero, the restoration receipt and the independently restored owner. Retain only the content-free JSON timing and dispatch records and reviewed grade counts. Place the named rows for each arm in a private `records.jsonl` beside its private outputs. Run `python3 -B -m jetson.ista134.grade "$dir" full` for the split comparison or use `traded` for each six-case screen. Only after inspection repeat with `--grade-reviewed` for restricted grading. Reuse a grade only when its answer and delivery are identical. The [report](report.py) reconciles the public receipts and old grades.

## Separating the effects

The [Round 133 grades](../../results/2026-12-18/lab-133/grades.json) show real mistakes in service start time, intermediate rejection, ranking and bounds on trapped water. A fifth response used Python's `set.issubset`, outside the grader's method list. Both operands in that reviewed expression are sets. For a [separate diagnostic](subset.py) bound to that exact answer digest, the equivalent `<=` comparison passed the example, 887 helper and 295 caller checks. Keep the official score at 15/20. The [diagnostic](../../results/2026-12-18/lab-134/subset.json) changes one expression and earns no credit. The sandbox and benchmark rules remain unchanged.

The [split trial](../../results/2026-12-18/lab-134/split.jsonl) observed 62 checkpoint saves and zero restores. For the first 390-token repair the splits occurred after tokens 13, 262 and 386. The visible answer matched the prior 32K version but generation including thinking rose from 404 to 626 tokens. Across 20 attempts only six visible answers matched the current profile. The [result](../../results/2026-12-18/lab-134/split-grades.json) recovered `dispatch_wait`, `stock_batches` and `rain_units` but lost `choose_jobs`. Both it and `highlight` had index errors, and `migration_order` remained unsupported. The split profile solved 17/20 in 423.38 seconds, compared with 15/20 in 412.84 seconds for the checkpoint-free r6 control. Reject this change.

### What changed the scores?

The [paired 8K runs](../../results/2026-12-18/lab-134/screen.jsonl) used the six tasks where the original and current profiles disagreed on a solve. The other 14 passed in all three complete studies. These selected cases measure the mechanism behind the losses. Their success rate cannot predict new work.

| Slot | Placement | Short prompt splits | Matched output and generation count | Solves on selected six |
| --- | --- | --- | --- | ---: |
| 2K reference | All experts on GPU | r6 | Historical | 5 |
| 8K | All experts on GPU | r6 | 6/6 against 2K | 5 |
| 8K | Three layers mapped to CPU | r6 | 6/6 against split 32K | 3 |
| 32K diagnostic | Three layers mapped to CPU | r6 | Graded directly | 3 |
| 32K current | Three layers mapped to CPU | No short splits | Graded directly | 1 |

Holding 8K constant, the placement change lost `highlight` and the unsupported `migration_order`. Holding 32K constant, turning off the short splits lost three solves and gained one. The same 32K cold answers survived the subsequent long prompt speedup. These results point to execution differences. They do not show that the model inherently becomes less capable with a longer window. The test does not identify the first differing arithmetic operation or establish behavior for an all-GPU 32K configuration.

The 8K GPU and mapped loads used 11,321.55 and 10,359.55 MiB of GPU model buffers respectively, plus 400.71 MiB each for the draft. Both passed startup checks and saved 20 checkpoints without restoring any. Minimum available RAM was 1,579 and 2,429 MiB. Restoring 962 MiB of GPU allocations on the current 32K profile would exceed its [memory margin](../ista133/README.md#long-inputs). Keep the 8K alternative separate.

### Follow-up interaction

The split trial recovered three solves but lost one, and the zero-penalty screen recovered a different set of three while retaining the existing solve. Neither passes on its own. One more diagnostic completes the split versus penalty comparison on the same six cases. Use `bash run interaction` in a new detached bundle, changing just the penalty from the native 32K split control. This scheduling comparison uses the verified r6 lab server. Require at least five including the existing solve to justify any work transferring this combination into the long-prompt router. If it fails, leave the running configuration unchanged and keep the six independent tasks unused.

### Transfer to the long router

The combined treatment passed the development screen. Run `bash run transfer` detached in its own new private directory. Build the [isolated extension](router.py) from pinned r6 with the existing long path, restoring the native user boundary and 128/4 splits for zero-penalty short text only. Suppress unused short snapshots. Test the entire 20-task bank on the actual 32K, batch 512, two-checkpoint configuration. The six repeated cases must match the screen by hash, finish and generation count. Count each case once. Require all 14 remaining solves as well, with no more than 2% extra elapsed time against the current 32K profile. Only a pass advances to the independent and long-context checks.

## 32K recovery attempts

| Setting | Verified solves on the six changed cases | Seconds for six | Retained choose_jobs |
| --- | ---: | ---: | --- |
| Current 32K | 1 | 129.73 | Yes |
| Original split schedule | 3 | 139.34 | No |
| [Zero presence penalty](../../results/2026-12-18/lab-134/zero-grades.json) | 4 | 121.23 | Yes |
| [Additional repair instruction](../../results/2026-12-18/lab-134/derive-grades.json) | 2 | 123.46 | No |
| [Original splits and zero penalty](../../results/2026-12-18/lab-134/interaction-grades.json) | 5 | 125.75 | Yes |

These are single passes over a selected development subset. No timing win is claimed. Removing the penalty fixed `dispatch_wait`, `migration_order` and `rain_units` relative to the current setup. The prompt change solved just `migration_order` and `rain_units` with a parse failure on `choose_jobs`. The [combined trial](../../results/2026-12-18/lab-134/interaction.jsonl) added `stock_batches` to the zero-penalty solves. It still missed the scoring rule on `highlight`. Only the combined treatment advanced.

The private transfer build passed all 33 routing parser tests. It stayed at or above 12,212 MiB available and below 45.54 °C across 33 build samples. The loader used the new library only in its temporary process and verified the loaded maps.

### Qualification if transfer passes

Only after a successful transfer, export the [frozen six new requests](../../quality/ista134/README.md) with the extra bundle option `--validation`. Keep the private transfer library at the checked `ista134d/candidate` location. Run `bash run validate` detached. Use the original 32K router with penalty 1.5 then the candidate with zero penalty on the new short specialist requests. Same order, no feedback, no retries. Grade both with the `fresh` group. Reject on any lost fresh solve or more than 2% slower total request time. Retain the original settings for all long prompts. Check all nine traces, three near-limit answers, same input counts, reused token counts and the same 32,768-token slot. Allow 5% run-to-run variation in pooled fresh prompt time and the near-limit first read, and one second in each aggregate warm timing. These are preservation checks, not a speed claim. Require all safety margins and external recovery checks as before.

### Full transfer and independent results

The [32K transfer](../../results/2026-12-18/lab-134/transfer.jsonl) reproduced all six selected answers and generation counts on the combined schedule. It passed all 14 remaining repairs. **19/20 in 381.28 s**, versus **15/20 in 412.95 s** on the current profile. [All 15 previous solves were retained](../../results/2026-12-18/lab-134/transfer-grades.json). The one miss was `highlight`, which omitted a penalty in ranking despite passing the example. The historical 2K setup instead missed `choose_jobs`. Only two visible answers matched the previous 32K answers exactly. No cutoffs. The router retained 32,768 tokens, batch 512, 1,024 output tokens and two long checkpoints. It saved zero short snapshots. The 406 samples had at least 1,581 MiB available and a peak of 49.06 °C.

The [new paired bank](../../quality/ista134/README.md) gave **5/6 in 107.42 s** on the [existing profile](../../results/2026-12-18/lab-134/before-grades.json) and **6/6 in 100.07 s** on the [candidate](../../results/2026-12-18/lab-134/after-grades.json). The original travel pass calculation chose a single-day ticket at every step. The candidate accounted for overlapping three-day coverage. Each answer was reviewed before independent restricted grading. Treat the gain as a single extra solution in six new projects. Neither bank establishes a general model ranking. Times cover complete requests, excluding model startup and offline grading. The short repair runs were single comparisons, so do not infer a sustained generation speed improvement.

### Long-prompt preservation

The [qualification load](../../results/2026-12-18/lab-134/validation.jsonl) returned all nine Python trace answers and all three 31,721-token recall answers with identical input counts, reused tokens and stripped hashes. The long comparison reused the [Round 133 reference](../ista133/README.md). These are single checks for preservation.

| Workload | Before | Candidate |
| --- | ---: | ---: |
| Three fresh inputs, prompt only | 49.803 s | 48.725 s |
| Three edited turns, total | 7.237 s | 7.332 s |
| Three follow-ups, total | 5.326 s | 5.457 s |
| Near-limit first answer | 114.903 s | 114.972 s |
| Near-limit changed ending | 2.383 s | 2.452 s |
| Near-limit repeat | 1.046 s | 1.048 s |

Minimum available memory was 1,380 MiB and peak temperature was 49.5 °C across 311 one-second samples. The router restored eight checkpoints and reused 31,465 tokens for the final change and 31,717 for its repeat. Keep the guard. Use `python3 -B -m jetson.ista134.report` to recompute the [summary](../../results/2026-12-18/lab-134/summary.json).

## Runtime boundaries

The [workstation](../../ga1a_os/PROJECT.md#model-selection) checks the optional router digest and loaded libraries. It selects the short repair treatment only for one guided Python function request with thinking enabled and at most 2,048 rendered input tokens. This study used 512 thinking tokens, now called Standard. A self-contained `/repair` uses empty history. In normal chat the system applies the same tuning only to a matching first message. The repeated-token penalty changes from 1.5 to zero for this request. The private router splits short text at the user boundary and 128 and four tokens before the end. The split uses the existing batch cap without allocating snapshots. Project edits, follow-ups, explicit specialist overrides, Off and larger inputs keep the existing sampling settings. The 2,048-token rule is a tuning cutoff. The 32K chat limit is unchanged.

On a reference device install only the independently qualified library into a new private `ista134/candidate` directory under the runtime. Verify the [pin](../../ga1a_os/ista_session.py). Keep the separate transfer directory for reproducibility. The bundled `workstation` stage checks an earlier recovered answer by digest and exercises normal chat and a follow-up. To revert, exit ISTA, check owner restoration, then move the optional directory aside. The earlier long router remains available. No owner binaries, services or profiles are replaced.

The [installed router check](../../results/2026-12-18/lab-134/workstation.jsonl) matched the verified `dispatch_wait` answer through the bundled workstation peer in 19.74 seconds. The ordinary chat and follow-up both recalled the expected value in 16.44 and 1.50 seconds. Minimum available memory was 1,492 MiB. The repair is a replay and does not count as another solve.
