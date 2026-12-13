# Round 29 · Adaptive prompt batching

[Plan](PLAN.md) · [Historical Short requests](../../results/2026-12-13/lab-29/history.json) · [Twelve fresh repairs](../../results/2026-12-13/lab-29/fresh.json) · [Summary](../../results/2026-12-13/lab-29/summary.json)

**Keep ordinary batching as the default.** With drafting, adaptive batching solved four of 12 new repairs, up from three. A fixed 128-token limit solved five but added 1.71 seconds to median prefill on the longer inputs. Both warrant a larger independent test with drafting. With Direct, both smaller-batch methods lost a working fix. Keep the [one-turn control](../../chat/README.md) optional and verify the result.

## Fresh repairs with Thinking off

All 24 adaptive calls matched their selected fixed counterparts on final answer hashes, grades, prompt chunk count, largest fill, proposals and acceptances. The policy reads only prompt length. These are 12 paired tasks and include the same caller checks across settings.

| Drafting | Prompt limit | Solves | Wrong | Cutoffs | Format failures | Median prefill | Median first answer | Gen. tokens/s | Requests + grading | Fixes/hour |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ordinary | Default | 3/12 | 6 | 2 | 1 | 1.47 s | 1.47 s | 39.25 | 39.54 s | 273 |
| Ordinary | 128 | 5/12 | 7 | 0 | 0 | 1.66 s | 1.66 s | 43.45 | 42.96 s | 419 |
| Ordinary | Adaptive | 4/12 | 6 | 1 | 1 | 1.66 s | 1.66 s | 41.42 | 38.38 s | 375 |
| Direct | Default | 4/12 | 7 | 1 | 0 | 1.44 s | 1.45 s | 16.38 | 57.20 s | 252 |
| Direct | 128 | 4/12 | 8 | 0 | 0 | 1.66 s | 1.66 s | 16.35 | 61.54 s | 234 |
| Direct | Adaptive | 4/12 | 8 | 0 | 0 | 1.67 s | 1.67 s | 16.37 | 53.62 s | 269 |

- **Eight inputs of 228–242 tokens.** With drafting, adaptive and fixed 128 both fixed **crossing** by excluding endpoints exactly at the threshold. The default answer had passed both public examples. No drafting solves were lost. Median prefill increased from 1.42 to 1.65 seconds. With Direct the gain was offset by a regression on **shelf_life**. The new answer checked only the first occurrence for adjacent copies, which passed both public examples.
- **Four inputs of 783–806 tokens.** Adaptive kept the original schedule and all four missed. With drafting, fixed 128 also recovered **openings** by summing a whole positive run. Median prefill was 2.80 s at default, 4.51 s at fixed 128 and 2.78 s on adaptive. Prompt length and task difficulty vary together. This comparison cannot determine a best threshold.
- **Failures.** At default, **fees** reached the token limit in both drafting modes. Ordinary drafting also cut off **border** and returned a prohibited assignment expression for **mirror_cost**. Adaptive avoided the **fees** cutoff but left the calculation wrong. Fewer generated tokens partly explain the shorter aggregate times on adaptive despite a longer median wait for the first answer.

These results concern a small set of synthetic Python edits. The measured rates exclude human review and service transitions. They do not establish sustained throughput or an accuracy gain on real repositories. Freeze new tasks for further comparisons.

## What changes on one turn

The private [server patch](build.py) extends [Round 24](../switch24/README.md). Check `GET /props` for `qwen4_depth_max=4`, `qwen4_prompt_batch_max=1024` and `qwen4_prompt_batch_auto_max=512`. Set the top-level `qwen4_prompt_batch` field on one `POST /v1/chat/completions` request. The [resident session](../../jetson/resident24/README.md) uses the same server throughout. The normal boost library lacks these controls.

| Request | Effective prefill limit | Prefix reuse |
| --- | --- | --- |
| Omitted or integer 1024 | Original 1,024 | Caller setting |
| String `"auto"` with 129–512 rendered tokens | 128 | Disabled |
| String `"auto"` for any other input size | Original 1,024 | Caller setting |
| Integer 128, 256 or 512 | Requested width | Disabled |

The count includes template tokens, history and context. The rule reads the full prompt length before prefix reuse. It avoids reprocessing long cached conversations in small chunks. A shorter prompt may fit in one ordinary batch and still cross several checkpoints. The reported limit is a ceiling.

The private build accepts the option for one text completion on a single-slot server started with `-b 1024 -ub 1024`. Invalid values return HTTP 400. A [negative test](sweep.py) checks a boolean, a float, two out-of-range integers, two invalid strings and null. Both SSE and ordinary Chat Completions expose the following in final `timings`.

- `qwen4_prompt_batch` gives the effective limit.
- `qwen4_prompt_chunks` counts nonempty prompt fills.
- `qwen4_prompt_peak` gives the largest fill. The slot log also reports the number of processed tokens. These counters contain no text.

The server limits the prompt filler and uses its width for the r6 near-end checkpoint policy. It preserves the logical checkpoint offset calculation. The original CUDA allocations, physical microbatch setting, DFlash2 model and decode path stay in place. Drafting and edit lookup still use [the existing route](../../jetson/router/ROUTING.md). Send `qwen4_depth=0` for Direct independently. Task-local negative values in the unused `t_max_prompt_ms` field carry a reduced limit without changing the binary layout shared with other translation units. This field is neither read nor parsed elsewhere in the pinned revision. Recheck it before any port.

## Historical Short repairs

All four controls reproduced the [Round 25](../direct25/README.md) final answer hashes, grades and proposal counters. The two prompts went from three fills each at the normal width to five with a 128 cap. The largest fills fell from 306 and 368 to 128. No cutoffs or format failures.

| Prompt setting | Drafting | Queue checks passed | Shared-ID checks passed | Proposals |
| --- | --- | ---: | ---: | ---: |
| Default | Ordinary | 61/110 | 57/110 | 1,951 |
| 128 | Ordinary | 58/110 | 110/110 | 1,920 |
| Default | Direct | 110/110 | 76/110 | 0 |
| 128 | Direct | 110/110 | 110/110 | 0 |

Both 128 requests recovered **spare_keys_shelf** by counting all IDs shared across each cut. The Direct answer matched the earlier physical 128 answer byte for byte with the draft model resident. The speculative answer passed with different code. **delay_refund** still required Direct. With ordinary proposals, the 128 answer charged time to an arrival at zero even with an idle clerk.

This reproduced one earlier answer while leaving the startup microbatch at 1,024. A server fill and an internal physical microbatch have different boundaries in the implementation. It cannot establish equivalence for other inputs or identify the numerical cause. Both tasks were selected for prior disagreement.

## Comparison design

All scored requests used one 32K slot, Q8 DFlash2 depth four, edit routing, greedy seed 1, presence penalty 1.5 and zero cached tokens. Two old Short prompts used 512 reasoning tokens within a 1,536-token cap. The [fresh bank](cases.py) used Thinking off with 128 output tokens. Every request provided the broken return line, caller, one failing test and one passing test. Four tasks also included an unchanged example caller. Every repair ran in every mode. Order reversed between consecutive tasks. Each adaptive request was sent to the server separately. No grade informed its choice.

The [independent reference checks](test_reference.py) cover 984 frozen expected outcomes and 13,104 additional small-input comparisons. Only the frozen outcomes score the new answers. The restricted Mac worker checks two public examples, 40 hidden function cases and 40 hidden caller cases per repair after manual review. The historical reassembly uses the original partner and 110 checks per task. A solve needs every check. Never run chat text directly.

Rates pool all generated tokens, including reasoning, over summed generation seconds. Time to first answer measures the first nonblank visible text. The model's prompt time is reported separately. Verified fixes/hour includes all requests and restricted grading in the arm. Build, startup, restoration, transfers, manual review and separate cache probes are excluded. The first measured request can include warm-up costs.

## Guard and cache checks

The private build passed in isolation with 32 samples, 45.156 °C peak and 12,307 MiB minimum available. One historical preflight stopped before service shutdown. After fresh idle checks a new job completed all eight Short requests. Both measured servers took 20 seconds to start. The historical run recorded 266 samples, 49.968 °C and at least 2,016 MiB available. The fresh run with probes recorded 330 samples, 51.125 °C and at least 2,002 MiB available. Both exited zero. We checked the process maps, matching profile and boost hashes, closed test port, released lock and idle healthy chat after restoration.

In the [nonstreaming cache probes](../../results/2026-12-13/lab-29/probes.json), repeating a 785-token prompt at 1,024 reused 781 tokens. With caching requested, explicit 128, 256 and 512 processed all 785 and reached the requested peaks in eight, five and four fills respectively. Two adaptive calls on the same 232-token prompt each processed all tokens in four fills. These checks measure dispatch only.

## Recheck the evidence

From the repository root, with no access to the Jetson or private responses required, run

```sh
out=results/2026-12-13/lab-29
shasum -a 256 -c "$out/frozen.sha256"
python3 -B -m unittest discover -s quality/adaptive29
python3 -B -m quality.adaptive29.report | diff - "$out/summary.json"
```

## Rebuild and rerun privately

Follow the [isolation rules](../../AGENTS.md#run-jetson-experiments-safely). Every job pauses normal access. Use a fresh directory per launch under the pinned runtime, separate from any installed session. The [builder](build.py) expects the unchanged [base builder](../switch24/build.py) beside it as `base.py`. Check both hashes and the installed isolation and monitor scripts against the frozen manifest. Run in Bash on idle verified boost, with `d` set to the relative private build directory.

```bash
umask 077
export PATH="$HOME/bonsai/tools/bin:$PATH"
ninja --version
nohup bash -c 'set -eu
  source round12/isolate
  python3 -B tune/monitor.py "$out/guard.csv" python3 -B "$2/build.py" 9>&-
' _ "$d-out" "$d" >"$d/dispatch" 2>&1 </dev/null &
```

Inspect dispatch, exit, telemetry, hashes, lock release and restored service before proceeding. The derived source SHA-256 was `f52462a4b7e1a7dedbe335747cd34116a4172e520444a193d288c32813e09c35`. The private library SHA-256 was `17dde37ff50075c987a8029fff9c980b646c7d69c91f784ad07d73cce2b62863`. No binary belongs in the source tree.

Prepare private jobs from the Mac root. Only the historical run needs the original reviewed Round 23 directory with `next.jsonl` and `first/`.

```sh
umask 077
python3 -B -m quality.adaptive29.prepare "$history" "$prior"
python3 -B -m quality.adaptive29.prepare "$fresh"
shasum -a 256 "$history"/requests.json "$fresh"/requests.json
```

Expect `cba60be67adf5f53d7c9a8093bbeb0af7639d3429949aca3283205f4e943e781` and `d4f05bfb6f97fe62e1bffd996bbffee1cc50926bf42d432104ea05f18f8bfe39`. Copy each prepared job and the verified private library into a new directory under the runtime root. Check all transferred hashes. Repeat preflight before each launch. In Bash set `d` to the relative job directory and run

```bash
umask 077
sha256sum "$d"/*.py "$d"/{run,requests.json,libllama-server-impl.so} round12/isolate tune/monitor.py >"$d/manifest"
nohup bash "$d/run" "$d-out" >"$d/dispatch" 2>&1 </dev/null &
```

Verify successful exit, maps, dispatch, counters, guard, restoration, profile, boost hashes, closed test port, released lock and healthy idle chat. Return only `exit`, `load`, `guard.csv`, `rows.jsonl`, `answers.private` and the fresh `probes.json` to new private Mac directories. Review the synthetic replies and prior partners as text. Reproduce in a fresh output directory with

```sh
python3 -B -m quality.adaptive29.grade "$reviewed_history" "$out/history.json" "$prior"
python3 -B -m quality.adaptive29.grade "$reviewed_fresh" "$out/fresh.json"
cp "$reviewed_fresh/probes.json" "$out/probes.json"
python3 -B -m quality.adaptive29.report "$out"
```
