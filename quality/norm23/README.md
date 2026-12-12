# Round 23 · How many experts help with code?

**Keep the trained eight-expert setting.** With thinking off, 16 routed experts produced no additional complete solves in either bank. On confirmation, plain 16 tied the control and took 35% longer. Calibration lost two solves. These are small direct-completion screens on one IQ1_M Jetson. They do not measure general intelligence or replicate high-effort chat on other hardware.

## What changed

[Ebing and Glavaš](https://aclanthology.org/2026.emnlp-main.2389/) investigate **reducing** expert count at inference. The [SGLang community proposal](https://github.com/sgl-project/sglang/issues/57122) extends the idea to **increasing** Qwen4 from 8 to 16. Its reported 210-task gain on an RTX PRO 6000 has separate controls and sessions. We tested both directions on the quantised model under a [frozen protocol](PLAN.md).

Let p be the routed probabilities in descending order and M(r) the sum of the top r. Standard routing assigns pᵢ / M(r). The [equation 4 correction](https://arxiv.org/html/2612.13386v1#S5) multiplies that result by M(r) / M(8). The [private graph](build.py) computes the equivalent pᵢ / M(8) for each selected expert. For four experts, gather eight probabilities for the denominator and send just four indices to the expert matmuls. For 16, include all 16 outputs in the sum. The shared branch and learned parameters stay fixed.

The [instrumented client](client.py) read probabilities and normalized weights for 549 position-layer combinations per setting. A 12-token prompt provides 12 rows per layer through layer 38. Layer 39 receives just the requested final position. Two single-token steps add 80 rows. Across 2,745 comparisons of complete vectors the [maximum element error](../../results/2026-12-13/lab-23/calibration.json) was 1.17 × 10⁻⁷ or less. Mean weight sums were 1 for plain settings, 0.648 for calibrated four and 1.559 for calibrated 16. This verifies the operation on that input. It cannot predict accuracy.

## Direct coding

[Development grades](../../results/2026-12-13/lab-23/dev.json) · [Confirmation grades](../../results/2026-12-13/lab-23/test.json) · [Tasks](cases.py) · [Independent reference checks](test_cases.py)

| Bank | Experts | Solved / 12 | Checks passed / 144 | Wrong | Format | Unsupported | Request + grade | Fixes/hour |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| DEV | 8 | 5 | 81 | 3 | 3 | 1 | 30.49 s | 590 |
| DEV | 16 | 4 | 83 | 5 | 1 | 2 | 37.71 s | 382 |
| DEV | 16 calibrated | 4 | 68 | 4 | 2 | 2 | 35.81 s | 402 |
| DEV | 4 | 4 | 60 | 5 | 2 | 1 | 24.99 s | 576 |
| DEV | 4 calibrated | 3 | 49 | 4 | 3 | 2 | 23.80 s | 454 |
| TEST | 8 | 8 | 115 | 4 | 0 | 0 | 26.63 s | 1,082 |
| TEST | 16 | 8 | 109 | 4 | 0 | 0 | 35.99 s | 800 |
| TEST | 16 calibrated | 6 | 102 | 5 | 1 | 0 | 34.40 s | 628 |

Each arm saw the same fresh Python prefixes within a bank. Greedy next token, one return expression, 80-token cap, no drafts, no chat template or thinking, cleared state and rotated order. We timed all requests and restricted grading, excluding process load, transfer, review, warm-up and tracing. No cutoffs in 96 completions. Peak 47.25 °C and at least 4,349 MiB available during coding. These short timings are descriptive. The production boost path has speculative decoding and different performance.

On DEV, plain 16 lost common_bundles. Calibrated 16 recovered that one but lost folded_index. Four experts also lost folded_index and calibration then lost closing_gain. On TEST, calibrated 16 included adjacent items in separated_pairs. Its second_mark used a lambda, which violated the expression grader’s format rule. The prompt did not list every worker restriction. That rejection alone cannot establish a reasoning error. The [DEV](../../results/2026-12-13/lab-23/dev_summary.json) and [TEST](../../results/2026-12-13/lab-23/test_summary.json) summaries count all rejections as unsuccessful answers.

## Short repairs

[Paired corrections](../../results/2026-12-13/lab-23/reason.jsonl) · [Summary](../../results/2026-12-13/lab-23/reason_summary.json)

Replay three previously graded requests from the [two-file experiment](../search23/README.md) at 512 reasoning tokens. Run one load per setting, rotated order, 1,536 total tokens, greedy seed 1 and presence penalty 1.5. All nine confirmed reasoning, used the coding route, had zero cached tokens and stopped without cutoffs. The control on the normal boost profile used the edits route. The isolated arms used the same prompt hashes and input token counts as boost. Only final function text was retained privately.

| Routed experts | Correct modules | Generated tokens | Requests + grading | Separate load |
| --- | ---: | ---: | ---: | ---: |
| 8 | 3/3 | 1,900 | 127.94 s | 18 s |
| 16 | 3/3 | 1,872 | 175.58 s | 19 s |
| 16 calibrated | 1/3 | 1,877 | 176.74 s | 19 s |

Calibration missed delay and used an unsupported set operation on spare_keys. Neither expansion added solves. Peak 48.50 °C, at least 4,205 MiB available. The ordinary boost attempts solved one of these three functions. We selected these requests knowing two had failed. This is a diagnostic, with no independent evidence of a general gain.

### Direct decoding fallback

The isolated control recovered delay and spare_keys. To look for regressions, we replayed the other six correction requests, including the exploratory mixed-magnitude case. All nine used the same reviewed failure prompts, tokenizer lengths and sampling settings as boost. All nine had a reasoning signal. We reused the initial answers, tests and original screens. Eight changed projects passed file verification with 110 checks each. The remaining four already passed on the first try.

| Same 12 projects with both screens | Solved | Corrections | Requests + grading | Fixes/hour |
| --- | ---: | ---: | ---: | ---: |
| [Boost retries](../../results/2026-12-13/lab-23/search/wider_summary.json) | 10 | 9 | 232.56 s | 155 |
| [Isolated eight-expert retries](../../results/2026-12-13/lab-23/direct_summary.json) | 12 | 9 | 397.70 s | 109 |

**Promising fallback, subject to confirmation.** All [nine modules](../../results/2026-12-13/lab-23/direct.json) passed, with two additional projects and no lost projects or cutoffs. The replay took 71% longer before loading. We batched the nine requests into two sessions with 18 seconds of loading each. A browser trial switches models for each answer, so its additional cost is higher. No first-pass quality change was tested. The two extra solves were already known when we chose to finish this comparison. This was a replay on failures from a single batch, and the wider search was informed by a missed bug. Repeat on fresh projects before recommending regular use.

The isolated configuration changes the library, active route, speculative drafting, context and batch together. The result cannot identify which one caused the difference. The observed comparison substitutes the isolated model for every selected correction. A policy that tries it only after another failed correction has different costs and has not been measured.

## One-turn experiments

Only the GA1A helper supports these controls. Use the [launch instructions](../../README.md#choose-how-much-work-to-spend-on-an-answer). The supplied Jetson has a private copy under `~/qwen4/lab23`. The ordinary profile and server library search path are unchanged. Enable access only for a trusted single user. Anyone with your live helper link can request a temporary model switch. A separate Linux gateway does not automatically gain control of another machine.

- **Direct decoding** uses the eight-expert control in the separate 4K server with no repeated layers or draft model.
- **Looping** selects the [Round 22](../probe22/README.md#eight-layer-placement) three-pass 16–23 region, carry 0.15 and blend 0.8. The other placements tied it. The middle region is a representative choice. This is independent of the older 12–27 sidecar.
- **More experts** selects plain 16. **Token calibration** adds the per-token reference mass. Neither repeats layers. The four-expert ablations and the previously unsuccessful learned recurrence remain offline experiments.
- **Thinking** and **Test repair** remain independent. Preview checks the selected trial and sources. Send checks the ordinary tokenizer before starting a trial. The 4,096-token window reserves 2,048 output tokens with thinking off or 3,072 with it on, plus framing. Start fresh with No new files for long questions. Oversized requests fail before the switch.
- [The helper](../../chat/lab.py) passes a bounded request over stdin to a fixed command. [The runner](turn) verifies the installation, idle boost, slot, lock, libraries and port, pauses boost, and runs one guarded [local server](one.py) on 127.0.0.1 port 18094. No draft or prefix reuse. It checks loaded libraries and streams the reply. It does not write the request, answer or reasoning to the trial directory.
- Allow time for loading and restoration. If another client is using boost, wait for it to finish. Other clients lose normal access during the trial. Closing the tab does not cancel restoration. There is no automatic resubmission. The child has a 540-second deadline, a 75 °C limit and a 1,200 MiB available-memory floor. Operational status and telemetry are in the private runtime under `runs/lab23.*/`.
- **Rollback** by closing the helper and launching normally without the environment flag. No profile change is required. After an interruption check the isolation lock, profile, exit record and healthy boost before using chat again. Follow [recovery](../../snapshots/2026-12-12-boost/README.md) if restoration failed. Never start a second model alongside an active trial.

## Reproduction

Replay saved verdicts on the source host without a model.

```sh
r=results/2026-12-13/lab-23
python3 -B -m quality.norm23.report "$r/dev.json"
python3 -B -m quality.norm23.report "$r/test.json"
python3 -B -m quality.norm23.reason_report "$r"
python3 -B -m unittest discover -s quality/norm23
```

For a new private build, follow [Round 22 setup](../probe22/README.md#native-trial-setup) through the isolated build. Keep its patched source and objects in lab-22-build. Check the [safety procedure](../../AGENTS.md#run-jetson-experiments-safely) before each job. Use fresh private directories. Never reuse a results path. Place build.py in a fresh relative directory d on the Jetson. Under the same guarded isolation procedure with Ninja on PATH run the following from the runtime root.

```sh
python3 -B tune/monitor.py "$out/build.csv" nice -n 16 python3 -B "$d/build.py" lab-22-build "$d"
```

Check the exit, hashes and restored boost. On the source host generate probe.cpp with `python3 -B quality/norm23/client.py quality/probe22/probe.cpp` and prompts.json with `python3 -B -m quality.norm23.trial dev`. Transfer both outputs plus run, trial.py and weights.py to d. Compile the native client on the Jetson and freeze the manifest.

```sh
g++ -O2 -std=c++17 -Illama.cpp/include -Illama.cpp/ggml/include "$d/probe.cpp" \
    -L"$d" -Lllama.cpp/build/bin -Wl,-rpath-link,llama.cpp/build/bin \
    -l:libllama.so.1 -lggml-base -o "$d/probe"
sha256sum "$d"/{probe,run,trial.py,weights.py,prompts.json,libllama.so.1} round12/isolate >"$d/manifest"
nohup bash "$d/run" fresh-output >fresh-output.log 2>&1 </dev/null &
```

Review calibration.json, stage exits, logs and guards. The first instrumented client incorrectly matched intermediate tensors. The second check expected 12 rows in the last layer. Both runs stopped before coding and restored boost. The final version matches exact names and checks the last position. Run TEST separately in a fresh directory, copying the same binaries and scripts, generating prompts with test, updating the manifest and prefixing the launch with `STAGES=code`. Retrieve code.private, code.csv, code.jsonl, code.exit and exit privately. After inspecting every synthetic answer on the Mac, run `python3 -B -m quality.norm23.report NEW.json --reviewed PRIVATE_DIRECTORY --stage dev` or substitute test. Never execute raw completions.

For a verified identical build only, run `bash quality/norm23/install lab-23-build3` from the Mac, replacing the argument with the private Jetson build directory. The [installer](install) checks the library hash and refuses to overwrite an existing lab. Different builds need separate qualification. The helper never compiles or installs anything itself.

### Replaying the Short diagnostic

Keep the private [replication package](../search23/README.md#reproduce) for this step. Generate requests.json using `python3 -B -m quality.norm23.reason "$root/next.jsonl"`. Only synthetic, previously reviewed replies are in these prompts. In a fresh Jetson directory d place that file, reason, reason.py and a copy of quality/loop20/trial.py named trial20.py. With the private lab installed and boost idle, run from the runtime root.

```sh
sha256sum "$d"/{reason,reason.py,trial20.py,requests.json} round12/isolate lab23/manifest >"$d/manifest"
nohup bash "$d/reason" short-output >short-output.log 2>&1 </dev/null &
```

Check guards, exit records, route logs, profile, memory and health. Copy only the private answers and per-arm jsonl, csv, load and exit files plus the overall exit into a private directory for local inspection. After review, use `python3 -B -m quality.norm23.reason_report NEW_RECORD_DIRECTORY --reviewed PRIVATE_DIRECTORY` where NEW_RECORD_DIRECTORY contains the source search/next.jsonl grades. Omit --reviewed to replay.

### Browser checks

Use the loopback fixtures in [the chat guide](../../chat/README.md#browser-verification). For one physical switch on a verified idle board with the SSH tunnel open, run `node chat/check_browser.cjs --plain --live --lab=loop`. Replace loop with direct, k16 or k16_alpha for the other settings. The last one uses Short. This checks one fixed synthetic Python calculation, the UI and the thinking signal. Check the private run’s mode marker, telemetry, exit, lock and boost health before each subsequent trial. Each live invocation temporarily stops ordinary service.

### Completing the eight-expert replay

After grading the Short diagnostic and wider search, use `python3 -B -m quality.norm23.direct prompts --reviewed "$root" >requests.json` in a private working area with the source root on PYTHONPATH. This selects the other five original reports plus the single wider correction. Repeat the isolated procedure in a fresh directory with that file and make a private copy of reason containing just `for mode in 8; do` in place of the three-arm loop before hashing. Retain the prior eight-expert controls from the Short run in "$root/short" and the six new replies in "$root/direct". Review the final functions. Run `python3 -B -m quality.norm23.direct grade --reviewed "$root" --out NEW_RECORD_DIRECTORY` alongside the completed search records. Replay the verified grades with `python3 -B -m quality.norm23.direct report` from the checkout.

[Live check results](../../results/2026-12-13/lab-23/browser.json) were 49.06 seconds for Direct decoding, 49.82 for Looping, 48.90 for More experts and 51.16 for calibrated More experts with Short. These are single end-to-end helper times for a tiny calculation, including restoration. Each got the correct integer, matched the server mode marker, reset the selection and returned to healthy boost. The tunnel reported refused connections to the normal port during the switch. This interruption is a real cost even for a two-token reply.
