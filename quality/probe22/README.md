# Round 22 · Detecting wrong code and testing repeated computation

## Failure detection on boost

**A broader search found three failures and helped fix two.** The [browser selector](../../chat/README.md#test-repair) accepts reviewed results, including counterexamples from a developer's own tests. It leaves thinking independent and never runs an answer.

| Policy on the same 12 projects | Complete | Model calls | Model + grading | Fixes/hour |
| --- | ---: | ---: | ---: | ---: |
| First patch | 5 | 12 | 56.24 s | 320 |
| Two visible checks per function | 7 | 18 | 164.41 s | 153 |
| Four visible checks per function | 7 | 18 | 164.41 s | 153 |
| Four plus small-input search on initially accepted patches | 9 | 21 | 218.37 s | 148 |

[Matched screen](../../results/2026-12-13/lab-22/coverage.json) · [Exploratory follow-up](../../results/2026-12-13/lab-22/sweep.json)

The [bank](cases.py) contains 12 new projects, each with 26 list tests, 41 integer tests and 26 caller checks. Review the first two or first four checks per function and the same two caller checks in both policies. All 1,116 checks determine credit. The first attempt used greedy Off at 512 total tokens. Short allowed one retry per selected module at 512 reasoning and 1,536 total tokens, presence penalty 1.5, no cache. A failing caller alone flags both modules. Preserve passing partners otherwise. Reassemble and retest the caller, then verify credited patches as files in the restricted grader.

The two screens chose exactly the same requests. We shared those six replies. One retry was unnecessary because a failing caller implicated a working partner. Four examples caught an incorrect disjoint-pair correction that still passed two. Neither screen caught a wrong page capacity, a flat peak or the fourth box in a trip. One first-pass loop exhausted the worker's CPU budget in both module and caller checks. No output hit its cap.

After seeing these misses, we froze a separate [small-input search](sweep.py). For the eight initially accepted projects, enumerate lists of length 1–4 over −1, 0 and 1 excluding existing cases, plus integer values 41–60. Compare both functions against the local reference. The 1,112 extra checks exposed all three misses. Give the model the first failure and a contrasting pass, then verify the original bank and new probes. The revised peak and trip functions passed. The header calculation still failed. Keep this optional. The additional 0.81 s of grading and 53.15 s of inference reduced fixes per hour. No passing solution needed a model call in this follow-up. The probe design is informed by the failures and needs independent replication.

Times include requests, failed attempts, restricted grading and reassembly. Exclude file verification, deployment, transfer and supervision. The approximate gaps between batch completion and grading were 10, 10 and 12 seconds, including transfer and agent inspection. No human review time was measured.

### Reproduction

Use the [Round 21 packaging and safety procedure](../budget21/README.md#reproduce) with a fresh private root and empty results directory. Freeze cases.py at SHA-256 `15ad51112ea548005f6e07a560a1caff39815eb38d829dbcd66b149963b9a0e0`. Substitute `quality.probe22.coverage` for the workflow module, use its first, next and finish stages with the same flags. For the follow-up, run `quality.probe22.sweep next` with the reviewed root and grades, package with stage next into the sweep directory, and run its finish stage only after review. Only send public prompts to the Jetson. Keep raw replies private.

## Eight-layer placement

The [16–23 pilot](https://huggingface.co/halofx/Qwen4-35B-A3B-Looping-Adapter) and [earlier 12–27 trial](../loop20/placement.md) use different adapters. To control for that, fit a new pair of scalar gates separately for each location on the actual IQ1_M model. The private [build](build.py) keeps the Round 20 state bookkeeping. No mixer tensors are moved. Neither published adapter is loaded for this comparison.

For each repeat, match the previous output's RMS to the original block input per token and residual stream. Interpolate from that original input toward the matched state by the carry gate. Repeat the eight physical layers with distinct attention and recurrent state slots. After three passes, interpolate from the first output toward the RMS-matched third output by the blend gate. Each candidate has 56 state slots. One pass uses 40. This tests a small adapter family. It cannot settle which location would work best with a full low-rank training run.

[Calibration and tasks](bank.py) · [Native driver](driver.py) · [Grader](report.py)

Fit by minimum mean next-token negative log likelihood on eight Python output predictions. Search carry 0.15 or 0.55 and blend 0.35 or 0.8. Score 16 separate digit predictions with unrestricted greedy decoding. Separately complete 12 Python return expressions from Round 18 development material. Use a raw prefix ending in return, 64 generated tokens maximum, first newline stop, no speculation or thinking. Clear state between prompts and disable graph reuse to apply gate changes. Include failed requests in the time to solve. Require all control solves plus higher verified fixes per hour before fresh confirmation. Timing is descriptive from one block per arm. No sustained speed claim.

### Native trial setup

Follow [the isolation procedure](../../AGENTS.md#run-jetson-experiments-safely). Keep fresh directories and the verified Round 20 patch on the Jetson. This experiment links a standalone process directly to the model with no server or networking. No chat template, router, speculative drafter, or cached continuations participate. Reserve port 18094. Check the source pin and active profile, and put Ninja on PATH. Use Round 20 build.py as base.py beside this directory's build.py and loop.patch. From the runtime root run the following build in its own guarded job inside [isolate](../../jetson/round12/isolate) with a fresh output argument. Check its exit, hashes and guard before starting model work.

```sh
python3 -B tune/monitor.py "$out/build.csv" nice -n 16 python3 -B "$d/build.py" "$d"
```

Set d to that relative build path. Copy probe.cpp, driver.py, run and the output of `python3 -B -m quality.probe22.bank` as prompts.json. Compile the client and freeze the inputs. Use a fresh destination in place of trial-output.

```sh
g++ -O2 -std=c++17 -Illama.cpp/include -Illama.cpp/ggml/include "$d/probe.cpp" \
    -L"$d" -Lllama.cpp/build/bin -Wl,-rpath-link,llama.cpp/build/bin \
    -l:libllama.so.1 -lggml-base -o "$d/probe"
sha256sum "$d"/{probe,run,driver.py,prompts.json,libllama.so.1} round12/isolate >"$d/manifest"
nohup bash "$d/run" trial-output >trial-output.log 2>&1 </dev/null &
```

Check logs, per-arm exits, loaded libraries, temperatures, RAM, profile and restoration. Review all private completions on the Mac. Only then use `python3 -B -m quality.probe22.report NEW_RECORDS --reviewed PRIVATE_FOLDER` with the numbered private, jsonl, csv and exit files plus outer exit. Omit --reviewed to replay records. Never execute raw completions. The native probe uses the pinned compatibility entry points for single-sequence decoding. Newer builds may require porting.

| [Region](../../results/2026-12-13/lab-22/placement.json) | Carry | Blend | Predictions | Python solves | Code + grading | Unsupported | Cutoffs |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| One pass | — | — | 4/16 | 4/12 | 32.02 s | 2 | 1 |
| 12–19 | 0.15 | 0.80 | 4/16 | 5/12 | 46.54 s | 2 | 0 |
| 16–23 | 0.15 | 0.80 | 4/16 | 5/12 | 47.17 s | 1 | 0 |
| 20–27 | 0.15 | 0.35 | 4/16 | 5/12 | 46.87 s | 1 | 0 |

All three added only noisy_reads. The other seven tasks still failed. The worker rejected unsupported string and dictionary methods in some answers. The raw prompt did not supply the worker's method list. No location improved the throughput screen, so no fresh confirmation or deployment. [Per-request measurements](../../results/2026-12-13/lab-22/regions.json) include loading separately. Each numeric task stops after one prediction by design. Its cutoff field indicates the absence of a newline at that point and does not indicate a truncated repair.

A [one-pass control with 128 tokens](../../results/2026-12-13/lab-22/limit.json) finished noisy_reads in 76 tokens and still failed three of eight checks. Its first 64 tokens matched the cutoff. Use bank.py with --limit and PROBE_ARMS=0 for this diagnostic. An initial attempt tripped the native 64-token check before generation. The corrected client permits up to 128. Discard the aborted run.

## Expert selection

The [native probe](probe.cpp) uses the evaluation callback on ffn_moe_topk tensors. Read eight distinct in-range IDs with the actual row stride. Compare sets for the same prompt, token position, physical layer and decode step. A ranking change alone scores zero. Exclude the shared expert. Match the first visit at physical layer i to state slots 40 + offset and 40 + width + offset on visits two and three. Only compare within one model invocation. Later generated tokens may differ across configurations.

Use the four first coding prefixes, each capped at 12 next-token predictions. The prompt forward pass predicts the first token. Only the subsequent 11 steps consume generated tokens. For each fitted narrow region first repeat the first prefix with carry zero. All three visits should receive the same hidden inputs and use independent cache slots. Reject misaligned rows, missing steps and invalid sets. Report the number of new IDs per comparison from zero to eight. Do not infer better reasoning, distinct specializations or speed from changed IDs. Instrumentation affects execution time.

For reproduction, build the native client in a fresh trial directory. Use `bank.py` as a module with `--trace` and the placement summary path. Add the verified original lab-20-build library and sidecar to the manifest. Set `TRACE=1 PROBE_ARMS="12 16 20 28"` for the detached run. Here 28 selects the original 12–27 adapter at three passes. It is a separate reference. Never load those trained tensors on an eight-layer region. Return only the numbered ids, jsonl, csv and exit files and outer exit to private storage. Run `python3 -B -m quality.probe22.routes PRIVATE_FOLDER REGIONS_JSON` for [aggregated histograms](../../results/2026-12-13/lab-22/routes.json). Keys such as decode12 compare visits 1 and 2, by_layer_12 pools both stages for that pair. Numeric keys 12, 16 and 20 denote starting layers.

| Region | Prompt 1 → 2 | Prompt 2 → 3 | Decode 1 → 2 | Decode 2 → 3 | Mean new IDs on decode 1 → 2 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 12–19 | 971/1,880 | 291/1,880 | 181/352 | 43/352 | 0.585 |
| 16–23 | 1,058/1,880 | 348/1,880 | 167/352 | 58/352 | 0.548 |
| 20–27 | 941/1,880 | 317/1,880 | 146/352 | 64/352 | 0.520 |
| Original 12–27 | 1,005/3,760 | 638/3,760 | 165/704 | 101/704 | 0.253 |

**Yes, the quantized model selected different experts.** On the original adapter, 23.4% of decode comparisons changed the set on pass two, yet 96.8% of individual selections were retained (178 replacements among 5,632 IDs). At pass three, 14.3% of sets changed relative to pass two. All 4,824 zero-carry set comparisons matched. These are correlated observations on four prefixes. More turnover did not separate the narrow regions on the coding score. This establishes the mechanism observed in [looped MoE research](https://arxiv.org/abs/2605.09165) on this build, without establishing a causal accuracy gain.

## Expert-only recurrence

The [Chain-of-Experts paper](https://arxiv.org/abs/2506.18945) describes sequential expert computation with dedicated routing. Here we test a much smaller intervention using the frozen router and a fitted adjustment per layer. From the original 12–27 trace, choose the four layers with the most first-to-second replacements per token, pooling prompt and decode. In physical order these are 21, 23, 25 and 27. This choice is exploratory.

Let x be the input of a layer's routed experts, y their first combined output, and match(a,b) rescale a to the per-token RMS of b. At those four layers only, form f = match(y,x) and z = match(x + 0.25 f,x). A second top-eight evaluation consumes z, routing with the existing projection of z + a f. Interpolate 25% toward the RMS-matched second result from y. The shared expert and attention still run once. The [implementation](expert.py) calls only the routed projection again. Fixed recurrence sets every a to zero. With recurrence disabled the original single path runs.

Train four coefficients by a single coordinate search over 0, −0.5 and +0.5, retaining the incumbent on ties. Minimize the mean negative log probability of the same eight training digits. The fitted values were 0, +0.5, +0.5 and −0.5. They are trial parameters only. Base weights and server profiles stayed unchanged. Expert-only recurrence needs no additional attention cache slots.

[New evaluation](recurrent.py) uses 16 separate Python output predictions plus 12 function completions with 18 tests each. The 36 code requests rotate order, three arms per task and one model load. Keep raw prompt, cache reset, generation and grading as above. Count a gain only for additional complete solves with no lost controls. Check time per fix separately. Numeric loss measures assigned probability. A lower loss by itself earns no additional solve.

For reproduction, keep the exact private placement build directory. In a fresh directory run `expert.py PLACEMENT_DIRECTORY NEW_DIRECTORY` under the build guard. It rebuilds one translation unit and links the other verified placement objects. Use the same client build and launch procedure with `PROBE_ARMS=0` and `python3 -B -m quality.probe22.recurrent` as the prompt generator. Use expert_report instead of report on reviewed replies. In another fresh run use recurrent with `--trace EXPERT_RECORDS` and enable TRACE=1 to verify second visits on the first four prompts. Use `python3 -B -m quality.probe22.verify_steps PRIVATE_FOLDER EXPERT_RECORDS` to check observed routed layers and set turnover. Timing excludes trace calls.

| [Fresh test](../../results/2026-12-13/lab-22/recurrence.json) | Training loss | Prediction loss | Exact predictions | Functions | Code + grading |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original | 2.059 | 2.595 | 2/16 | 10/12 | 23.91 s |
| Fixed second step | 2.092 | 2.580 | 2/16 | 10/12 | 24.51 s |
| Fitted router | 2.051 | 2.570 | 2/16 | 9/12 | 24.71 s |

The fitted adapter lost odd_positions, starting at index zero instead of one. All three missed removing the outermost zeros and computing a nonnegative maximum rise. All returned complete expressions. Training took another 13.82 s of requests. [Records](../../results/2026-12-13/lab-22/experts.json) include a shared load of 17.72 s. This small fit changed the predictions' likelihood but added no solves. Reject both variants for deployment. The result applies to this coefficient search on a frozen model. Larger adapters trained directly on code are untested.

[Separate step trace](../../results/2026-12-13/lab-22/steps.json) verified two routed evaluations at each selected layer and one at each other layer on every traced forward pass. For each variant, four prefixes and seven decode steps per prefix gave 844 token-layer comparisons. Fixed recurrence changed 618 sets, averaging 0.99 new experts out of eight. The fitted adapter changed 714, averaging 1.78. This larger change accompanied a worse coding score.

### Replay without the Jetson

Run from the source root. These checks replay the aggregate evidence, schedules and trace controls without loading weights or executing any generated functions.

```sh
r=results/2026-12-13/lab-22
python3 -B -m quality.probe22.coverage report
python3 -B -m quality.probe22.report "$r/regions.json"
python3 -B -m quality.probe22.expert_report "$r/experts.json"
python3 -B -m unittest discover -s quality/probe22
```
