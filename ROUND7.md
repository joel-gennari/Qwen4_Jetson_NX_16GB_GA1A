# Round seven · 2026-12-12

## Trial decisions

The working reference is [T6](jetson/profile.fast), 32,768 tokens, T6, r6 checkpoint policy, full precision KV, batch 1,024 and Q8 DFlash2 depth three. Preserve the profile, manifests and libraries. No model, system service, clock or network changes. Synthetic prompts only. Never execute generated code. Keep the existing single-slot thermal and RAM guard on isolated processes, including the one-second samples.

1. Compare the new backend on six generation and two editing prompts, then on three longer creation tasks. The primary speed measure is total generated tokens divided by summed generation seconds on the latter. Record wall time too. For a transparent GPU upgrade require identical answers and routing on the short suite, identical longer answers and better generation speed. The previous longer answers include a known error confusing SKU and order ID. This is a reproducibility comparison only.
2. Test feedback-based drafting on the same GPU. On single-sequence greedy coding start at three and consider four after 21 or more accepted tokens per eight verification rounds. Move down at 22 or fewer out of 32. The gap limits oscillation. Test boundaries locally. Instrument actual selected depths and compare with fixed depth. Retain fixed drafting for normal chat unless the adaptive path actually switches, speeds up the comparison and preserves the answers. Nonadaptive paths use the configured maximum in the isolated trial.
3. Follow the [context estimate](jetson/round7/CAPACITY.md) at 512 physical batch, starting with 40,960 and 36K source. Compare an extraction, a continuation, a changed suffix and a small edit. Only consider 49,152 with 44K source if the first four answers are correct and sampled memory stays above 1,850 MiB. Larger windows are opt-in because reducing batch size can increase prompt time.
4. Check that semantic retrieval preserves identifier search and measure paraphrases separately. Show only local user-authored suggestions and save only on an explicit click. Test dismissal, acceptance, correction and project isolation. No automatic project history capture.

## Reproduction

Use a clean matching Jetson installation with the previous libraries and pinned source. Preserve original runs. Copy [round7](jetson/round7/) next to lab and the [GPU experiment](dot-experiment/round7/) to dot-experiment. Build and check the latter separately. From the Jetson project with the normal server stopped, run these one at a time after checking each result. Use a fresh destination for any repeat.

```sh
export PATH="${QWEN4_VENV:-$HOME/qwen4/.venv}/bin:/usr/local/cuda/bin:$PATH"
umask 077
mkdir lab-07
c++ -std=c++17 round7/test_depth.cpp -o lab-07/test_depth && lab-07/test_depth
nohup python tune/monitor.py lab-07/build.csv nice -n 16 python -B round7/adapt.py >lab-07/build.log 2>&1 </dev/null &
# After both builds are complete and qualified
export CANDIDATE=dot-experiment/round7/t7
nohup python tune/monitor.py lab-07/t7.csv ./round7/trial t7 32768 1024 code sustained >lab-07/t7.log 2>&1 </dev/null &
# Wait for exit and check hashes, process maps, thermal samples and answers.
ADAPT=1 nohup python tune/monitor.py lab-07/adaptive.csv ./round7/trial adaptive 32768 1024 code >lab-07/adaptive.log 2>&1 </dev/null &
```

Read the dispatch log, per-trial exit, command and loaded libraries. Keep the isolated server logs on the Jetson. For larger context, use the same monitor with `./round7/trial wide 40960 512 long` and default depth three. The environment variable PROBE controls source tokens, default 36,000. Without CANDIDATE, the trial loads T6.

## Larger context and release

After qualifying the GPU use `./round7/trial wide 40960 512 long` then, when the gate permits, `PROBE=44000 ./round7/trial wide48 49152 512 long` under separate monitor invocations. Keep the same CANDIDATE and omit ADAPT. Both passed all four answers. Production defaults to boost. Check hashes with `sha256sum -c boost.sha256`. The [live suite](jetson/round7/live_suite) requires the new profile, the three prompt modules from [quality](quality/) and a fresh results directory. Launch it from the Jetson project via `nohup ./round7/live_suite >lab-07/suite.log 2>&1 </dev/null &`. Check the dispatch log, the suite exit, per-request counts, process maps and [thermal samples](results/2026-12-12/lab-07/). The live guard covers benchmark clients, not the standalone server. Run [collect_round7.sh](collect_round7.sh) to copy only synthetic benchmark records and recompute the speed summary. Keep other conversations off the server until the checks finish.

| Slot | Source tokens | First answer | Continuation | New suffix | Edit | Lowest sampled available memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [40,960](results/2026-12-12/lab-07/wide/long.jsonl) | 36,006 | 134.78 s | 1.09 s | 1.26 s | 2.66 s | 1,894 MiB |
| [49,152](results/2026-12-12/lab-07/wide48/long.jsonl) | 44,006 | 165.15 s | 1.10 s | 1.29 s | 2.73 s | 1,793 MiB |

The long probes share a synthetic inventory generator. Timings include prompt and reply with the model already loaded. Continuations benefit from the single slot retaining the prefix. The separate 32K trial used a different physical batch and less source. The timing difference cannot be attributed solely to the configured capacity. See the [paired coding comparison](quality/README.md) for a separate reasoning test added at the user's request.
