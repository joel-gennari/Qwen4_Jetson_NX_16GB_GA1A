# Round 62 · CUDA and authored repairs on the 16 GB Orin NX

**15 December 2026** · [Decision rules](PLAN.md) · [Frozen tasks](cases.py) · [Reference and defective implementations](test_cases.py)

**Keep IQ1_M boost at 32K.** The primary score favoured IQ2_XXS by two repairs. Both of those net points disappear when the grader accepts an ordinary Python string method. The models solved different problems. Each got ten working repairs through the same expanded checks, and IQ1_M had 1,036 MiB more RAM available at its minimum.

## First attempts on 12 new Python projects

| Measure | IQ1_M | IQ2_XXS |
| --- | ---: | ---: |
| [Original restricted grader](../../results/2026-12-15/lab-62/primary.json) | 8/12 | 10/12 |
| [Separate diagnostic allowing islower](../../results/2026-12-15/lab-62/diagnostic.json) | 10/12 | 10/12 |
| One complete fenced implementation | 11/12 | 12/12 |
| Length stops | 0 | 0 |
| Generated tokens including thinking | 7,672 | 7,106 |
| Generation tokens/s | 38.54 | 33.37 |
| Total request seconds | 216.03 | 228.59 |
| Verified solves/hour, original grader | 132.94 | 157.03 |
| Verified solves/hour, diagnostic | 166.17 | 157.03 |
| Minimum available RAM | 2,890 MiB | 1,854 MiB |
| Peak temperature | 48.468 °C | 49.156 °C |

One block per model, IQ1_M first. Both used 8K boost, Q8 DFlash2 depth four, a 512-token thinking allowance within 3,072 tokens, matched input counts, temperature zero, seed 1, presence penalty 1.5, cold prompts and the coding route. Every completion had a thinking signal. Generation rate uses total tokens divided by summed generation seconds. Verified solves/hour includes all request time and sandbox grading, excluding transfer, startup and human inspection. Treat those rates as descriptive for this workload.

**Why report both scores?** IQ1_M used `str.islower()` in edits and history. The project allowed string methods but the original sandbox rejected that method before running the checks. We added an [opt-in diagnostic](../test_grade.py) after inspecting IQ1_M. It allowed only that additional method and repeated grading for both models without changing a line of their answers. Both previously blocked functions passed all checks. The diagnostic is exploratory and the original grades remain available.

### Where the answers differed

- Both passed badges, notes, mosaic, syllables, seats and tiles. With the added method both also passed edits and history.
- IQ2_XXS passed ferry and relay. IQ1_M mishandled the first-jump fee on ferry, failing 83 helper and 25 caller checks. Its relay answer supplied two competing functions. We rejected the whole reply without choosing one.
- IQ1_M passed gears and lanterns. IQ2_XXS rotated in the wrong direction on gears, failing 17 helper and seven caller checks. It allowed adjacent positions on lanterns, failing 189 helper and 63 caller checks.
- All three functional misses also failed the public example. That makes an independently verified failure a useful candidate for a controlled retry study. Neither model received a retry here.

One task changes the score by 8.33 percentage points. This sample cannot resolve a four-point advantage or prove equal coding ability. The next comparison should freeze the supported string methods before generation, test harder unseen projects and count fixes per hour with and without failing-test feedback.

## Did the earlier choice test reject good answers?

Yes. On a separate [four-case IQ1_M replay](../../results/2026-12-15/lab-62/format.json), the old exact-letter rule accepted only manifest. The [whole-response parser](../response_format.py) also recognised caption and paint as correct and ledger as a wrong choice. This small check deliberately targeted three known formatting failures and one control. The original [Round 61 scores](../variants61/README.md) stand. There is no corrected total for replies we did not keep.

The lab now records exact and wrapper-aware scores separately for choices. For Python, it accepts a complete plain function or one complete code fence and checks the signature. It never tries several blocks or selects a patch using the tests. Ordinary chat, editor and raw replies are unchanged.

## How much does the tuned CUDA library help IQ2_XXS?

[Three matched coding prompts](../../results/2026-12-15/lab-62/speed.json) reached 192 tokens in each configuration. We compared the same IQ2_XXS target with thinking off, the same Q8 draft, the same 8K window, a physical batch of 1,024, 512-node CUDA graphs, the coding route and cold prompts. The r6 router, compact sampler, shortlist, contract template and other settings were identical throughout. **Stock here describes only the CUDA library.** The earlier [Round 61](../variants61/README.md) already used the tuned version.

| IQ2_XXS configuration | Generation tokens/s | Including request overhead | Total request seconds | Accepted / proposed |
| --- | ---: | ---: | ---: | ---: |
| A · Stock CUDA, depth four | 25.99 | 22.80 | 25.26 | 389 / 731 |
| B · GA1A CUDA, depth four | **33.79** | **28.62** | **20.13** | 389 / 731 |
| C · GA1A CUDA, depth three | 31.92 | 27.30 | 21.10 | 362 / 628 |

**Keep B.** The [existing GPU optimisations](../../dot-experiment/group15/README.md) raised generation throughput 30.01% over A. The output hashes, input and output counts, stop reasons and draft counts matched on all three prompts. Depth three lost 5.53% against B, was slower on all three and changed two output hashes. The [worker](worker.py) checked the pinned libraries in process memory before and after each group. Runs alternated ABC, CBA, ABC. The guard recorded a minimum of 1,889 MiB available and a peak of 46.875 °C. Rates divide summed tokens by summed time. These short prefixes measure throughput only. We never executed them.

The [IQ2_XXS inventory](../../results/2026-12-15/lab-61/metadata.json) has 24 IQ2_XXS gate and up pairs versus 32 in [IQ1_M](../../portability/baseline.json). The current [five-position implementation](../../dot-experiment/group15/link.py) targets that type. Profile the eight IQ2_XS and eight IQ2_S pairs before writing another kernel. A layer count alone says little about time spent there. [Earlier tracing](../../jetson/round11/README.md) found little room between adjacent graph launches.

## What counts as a working repair?

Each model sees a new caller, an empty helper with an exact signature, a contract and one public caller example. It must supply the complete function. No answer choices, retries, generated plans or feedback. Challenges include proportional allocation above 10¹⁸, wildcard rotations, cyclic graphs, undo and redo, and fee rules for a sequence of jumps.

The [test bank](test_cases.py) fixes the prompts and expected results with a digest. All twelve hand-written references passed the restricted grader. A distinct deliberate defect in each function failed both the helper and caller banks. Each full run contains 2,921 hidden helper cases, 976 separate hidden cases through the supplied caller and 12 public examples. The banks are generated independently of model replies. Only public evidence travels to the Jetson.

The [Mac evaluator](evaluate.py) tests each reviewed answer alone and again inside the supplied caller in the [restricted worker](../worker.py). It nests the unchanged function body inside the caller for the integration tests. This tests the supplied interface without importing generated files. An example alone is insufficient. Any failed case, mutated input, invalid format, unsupported implementation or cutoff costs the task. This is a small test of editing one function with the relevant files supplied. It cannot establish performance on file discovery, multi-file changes, full build systems or long interactive sessions.

## Reproduction

Run the [local tests](../../AGENTS.md#test-locally-first) for quality/variants61, quality/repair62 and portability. For live work follow the [device procedure](../../AGENTS.md#run-jetson-experiments-safely). Check the [candidate inventory and all four weight hashes](../variants61/README.md#what-ran), boost binaries and profile first. Require idle running boost with no clients. Each session stops ordinary chat temporarily and must restore it. The [Round 52 manager](../../jetson/snapshot52/manager.py) supplies the lock, one-second guard, isolation and restoration. No snapshots are enabled.

Use a new private bundle per mode from the repository root. Run `format`, then `speed`, then `code` after checking the results of the first two runs.

```sh
set -e
mode=format
private=$(mktemp -d)
d=$(ssh jetson 'cd ~/qwen4 && mktemp -d snapshot52-XXXXXXXXXX')
python3 -B -m quality.repair62.prepare "$mode" "$private/$d"
scp -q "$private/$d/"* "jetson:qwen4/$d/"
ssh jetson "cd ~/qwen4 && (nohup bash $d/run >$d/dispatch 2>&1 </dev/null & echo \$! >$d/pid)"
```

Monitor dispatch and guard samples. Wait for a successful exit and confirm the prior profile, library hashes, chat health, port and lock release. Inspect device logs, then collect privately.

```sh
for f in dispatch exit state.before profile.before guard.csv stats.json
do
    scp -q "jetson:qwen4/$d/$f" "$private/$d/"
done
scp -q "jetson:qwen4/$d/*.jsonl" "$private/$d/"
cmp "$private/$d/profile.before" jetson/profile.boost
python3 -B -m quality.repair62.report "$mode" "$private/$d"
```

For `code`, inspect the private synthetic answers as text first. The last command requires `--reviewed` for that mode and runs only on the Mac with the sandbox available. For the separate diagnostic rerun the same report with both `--reviewed` and `--islower-check`. Keep replies, raw logs and temporary bundles outside Git. Inspect aggregates before sharing. Replays are development checks only.
