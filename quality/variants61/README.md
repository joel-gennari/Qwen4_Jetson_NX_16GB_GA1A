# Round 61 · Qwen4 patch selection on the 16 GB Orin NX

**15 December 2026** · [Plan before inference](PLAN.md) · [Questions and scoring rules](CASES.md) · [Aggregate results](../../results/2026-12-15/lab-61/summary.json)

**Keep IQ1_M boost at 32K.** IQ2_XXS earned one more direct solve at 8K and qualifies for a fresh comparison. The dominant failure was delivery. Only 17 of 48 requests returned a single letter. A score here counts both following the output instruction and choosing the right expression.

| Target | Evidence | Correct /12 | Wrong letter | Format | Request seconds | Generation tokens/s | Accepted drafts | Correct/min |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| IQ1_M | Direct | 2 | 0 | 10 | 113.09 | 39.07 | 2,556/4,932 | 1.06 |
| IQ2_XXS | Direct | 3 | 1 | 8 | 173.31 | 31.61 | 3,324/6,724 | 1.04 |
| IQ1_M | Checked example | 4 | 1 | 7 | 147.55 | 39.88 | 3,548/6,608 | 1.63 |
| IQ2_XXS | Checked example | 6 | 0 | 6 | 164.57 | 33.33 | 3,381/6,296 | 2.19 |

All 48 requests finished normally with a thinking signal. No transport failures or length stops. Request time covers the streamed answer, including prompt processing, and excludes startup and separate token counts. Generation rate divides summed output tokens by summed generation time. One block per target, IQ1_M first. Treat timing as descriptive. There were no alternating repeats for a performance claim.

- **Precision at fixed evidence.** IQ2_XXS gained marquee and paint directly, both format failures on IQ1_M, and lost arches to a wrong choice. With examples it gained arches and occupancy and lost none.
- **Evidence at fixed precision.** IQ1_M gained duty, paint and thermal but lost arches. IQ2_XXS gained arches, duty, occupancy and thermal but lost marquee. Six of the seven gains came from earlier format failures. Only arches on IQ2_XXS went from a wrong letter to a correct one.
- **Next comparison.** Test fresh two-file repairs where Qwen4 writes a patch. Freeze the delivery rules and distinguish a usable answer from a functionally correct implementation under independent tests. Include a direct control on each model. Qualify the output format on separate disposable tasks first. Keep the [grammar issue with thinking](../effort/README.md) in mind.

## What did a format failure look like?

After scoring we replayed [four selected IQ1_M requests](../../results/2026-12-15/lab-61/format.json) in a separate guarded run. Input and generated token counts, completion status and format status matched the originals. Caption, ledger and paint each returned a single choice letter with extra characters around it. Manifest again returned a bare letter. The [classifier](worker.py) only checks for one uppercase A–D surrounded by characters outside ASCII letters and digits after trimming. It keeps neither the surrounding text nor the letter for this replay. We cannot tell whether those three choices were right, or generalise to the other 28 failures. Scores stand.

## Fit on the board

Stock startup minima were 4,184 and 3,228 MiB available. With boost, the minima were **2,792 MiB on IQ1_M and 1,849 MiB on IQ2_XXS**. Peak temperatures were 48.687 and 49.375 °C respectively. The one-second guard stayed within its 75 °C and 1,200 MiB limits. After the trial, the original 32K IQ1_M profile was serving again, the hashes matched and the lock and trial port were free.

The [IQ2_XS target](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/tree/3260a77d6f04ad2a5b227b1915b6a1d148140fad/UD-IQ2_XS) adds 1,077,583,872 bytes over IQ2_XXS. If resident memory rose by the same amount, only about **821 MiB** would remain. We did not load it. Even IQ2_XXS at 32K would require an estimated [600 MiB more for target and index cache](../../QUALITY_AND_SSD.md#actual-cache-footprint-and-mflashkv-decision) than at 8K, leaving little margin. Both projections depend on placement and other allocations. First budget a common lighter configuration or use a separate host. The 8K screen does not qualify the normal client window, kernel parity, cache reuse or a speed upgrade.

## What changed

Each question supplied the relevant caller and helper, with one return expression missing. The model chose among four expressions. We varied the precision of the same Qwen4-35B-A3B checkpoint, then measured the effect of adding one checked example within each precision. These examples show what the caller should return. They do not reveal the answer key. Each request was independent, with the two conditions interleaved in alternating order. The [local checks](test_cases.py) compare all four hand-written options against 1,137 inputs across the 12 cases and check the examples independently. No model answer was executed.

**How helpful is one example?** A separate [coverage check](test_cases.py) found that five examples rule out all three wrong choices. Six leave two plausible choices and one leaves three. A single visible test can pass a wrong repair even in this small setting. Keep independent checks for the final decision.

This measures whether Qwen4 recognises a correct repair with the right files already present. Retrieval, writing a patch from scratch, receiving feedback after a failure and using the full editor workflow are separate questions. A single changed answer moves the score by 8.33 percentage points. Keep all twelve cases and examples out of future independent comparisons.

## What ran

The [candidate inventory](../../results/2026-12-15/lab-61/metadata.json) flagged changes to the target's tensor types, expert layout and associated fingerprints. The tokenizer, order of 248,320 token IDs, template and parameter fingerprints matched the [baseline for each role](../../portability/baseline.json). The header report leaves weight hashes empty. We separately checked the [IQ1_M, shared IQ4_NL table and Q8_0 draft hashes](../../snapshots/2026-12-12-boost/weights.sha256) and the [pinned Unsloth IQ2_XXS target](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/tree/3260a77d6f04ad2a5b227b1915b6a1d148140fad/UD-IQ2_XXS). Its first shard was 11,876,524,128 bytes with SHA-256 `a3279790ac5ed52479275f9d7877f473f98261620541184d51a46d4414e2cc3b`.

Both targets first had to return the correct digit using stock llama.cpp without a draft. Both repeated the check under [boost](../../jetson/boost.sha256). Only boost ran the scored comparisons. We used one 8,192-token slot to leave RAM headroom on both targets, DFlash2 depth four, physical batch 1,024, the coding route, greedy decoding, seed 1, presence penalty 1.5 and 512 thinking tokens within 3,072 total. The [worker](worker.py) checked for a cold prompt, the expected target, loaded libraries and route. The [report](report.py) compares rendered input counts and checks the request order, telemetry, completion and restoration. A normal finish and the exact correct letter after trimming whitespace were required. A length stop always counted as a cutoff.

## Reproduce as a development check

Run the [portability checks](../../portability/README.md#inspect-a-candidate) and verify weight hashes first. Follow the [device procedure](../../AGENTS.md#run-jetson-experiments-safely) on an idle, running boost service with no other users. This temporarily pauses chat. The bundle uses the [Round 52 manager](../../jetson/snapshot52/manager.py) for isolation, locking and restoration. Its directory naming convention still applies. The worker does not enable snapshot endpoints.

From the source root, prepare a new private bundle and launch it detached.

```sh
set -e
python3 -B -m unittest discover -s quality/variants61
private=$(mktemp -d)
d=$(ssh jetson 'cd ~/qwen4 && mktemp -d snapshot52-XXXXXXXXXX')
python3 -B -m quality.variants61.prepare "$private/$d"
scp -q "$private/$d/"* "jetson:qwen4/$d/"
ssh jetson "cd ~/qwen4 && (nohup bash $d/run >$d/dispatch 2>&1 </dev/null & echo \$! >$d/pid)"
```

Monitor `dispatch`, `guard.csv` and `exit` in the new directory. Wait for exit code zero and verified restoration. Check SSH, the original profile, chat health and release of the experiment lock. Inspect the synthetic server logs locally on the board. Collect the following privately and review only the aggregate for publication.

```sh
for f in dispatch exit state.before profile.before guard.csv stats.json IQ1_M-boost.jsonl IQ2_XXS-boost.jsonl
do
    scp -q "jetson:qwen4/$d/$f" "$private/$d/"
done
cmp "$private/$d/profile.before" jetson/profile.boost
python3 -B -m quality.variants61.report "$private/$d"
```

For the separate [format diagnostic](PLAN.md#separate-format-diagnostic-after-scoring), repeat with a new directory and add `--format-check` to the preparation command. It runs only four IQ1_M requests plus startup under boost. Collect the IQ1_M file, dispatch, exit, profile, state and guard separately. Compare the four shapes and counts to the corresponding direct requests. The main report intentionally rejects a diagnostic bundle.
