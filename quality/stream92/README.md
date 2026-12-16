# Round 92 · Reusing long streams through the headless API

The [client helper](../../chat/STREAM_SECTIONS.md) is opt-in for ordered sections with trusted local checks. It keeps old text on the client. The full revised specification goes to the model with an instruction to generate just the remaining sections. There are no engine changes. Cline does not use this helper.

## What was measured

[Round 91](../../jetson/reuse91/README.md) asked the target to verify proposals from a short interrupted answer. This comparison tests a different hypothesis. If the client can prove a complete leading section still satisfies the changed requirements, avoiding generation of those tokens should save time on large files. Treat a revised answer as successful only when it passes the full current contract. Keep ordinary regeneration available. A bad combined result allows one complete regeneration. Record retries, cutoffs and incorrect results separately.

Each arm asks for the original 220 lines, closes a real HTTP stream after 201 newline characters, verifies the interruption and waits for the slot. The pairs alternate AB and BA order. A asks for the entire revised program. B checks the leading section, generates the remaining code and checks the combined result. The wall clock starts at cancellation and includes slot release, checking, all generation calls and request accounting. Initial drafts, typing, SSH and any human review are excluded. These are single observations on synthetic, repetitive tasks. They cannot estimate an average speedup for different projects.

The [bench](bench.py) uses the authenticated loopback endpoint on boost72, r88, 32K, qwen4-off, direct plain text, normal prompt caching, greedy sampling, a 3,072-token response cap and one active model request. The two [owner pairs](../../results/2026-12-16/lab-92/owner.jsonl) used 1.10.1. The [package replay](../../results/2026-12-16/lab-92/package.jsonl) used a disposable 1.11.0 install, temporary state and a private loopback gateway on the same Jetson. The owner's selected version stayed unchanged.

| Revision after line 201 | Lines kept | New tokens, A / B | A wall | B wall | Checks |
| --- | ---: | ---: | ---: | ---: | --- |
| Python constants | 200 | 2,440 / 240 | 37.54 s | 4.64 s | Identical complete outputs |
| JavaScript constants | 200 | 2,860 / 260 | 44.63 s | 5.51 s | Identical complete outputs |
| CSS declarations | 200 | 3,072 / 300 | 47.54 s | 5.69 s | A cutoff, B passed |
| Python function bodies | 100 | 1,980 / 1,080 | 67.44 s | 36.25 s | Identical complete outputs |

The first three pairs change the final 20 names. Every line must have the right identifier, value and order. Each pair started from identical interrupted text by SHA-256. Both Python and JavaScript passed with approximately eight times faster revisions. This excludes the original 34–40 seconds already spent drafting. CSS hit the cap on the first owner attempt. The original collector rejected that stream without saving a row. The revised collector records the stop reason and token count. The repeated pair on 1.11.0 confirmed the cutoff. No timing ratio is assigned to an incomplete control.

The [middle edit](../../results/2026-12-16/lab-92/middle.jsonl) changes 50 of 110 two-line Python functions from addition to subtraction. The first draft without a layout example never qualified for the interruption. With an example of a two-line function in both prompts, the next pair reached 201 lines and produced identical source and result hashes across arms. The client kept the first 50 functions, discarded the changed group and regenerated everything after it. Both revised modules matched the target syntax tree without execution. The revised time fell 46.3%. This is a repeat after prompt adjustment.

For the three successful controls combined, revision time fell from 149.61 s to 46.40 s and new tokens from 7,280 to 1,580. No accepted case required a second attempt. These figures exclude the CSS cutoff, the initial unqualified function draft and the time spent writing each original draft. Do not attribute the savings to faster GPU decoding. The model generated fewer tokens.

The one-second client guard recorded peak temperature and minimum available memory of 48.41 °C and 2,098 MiB on the owner batch, 48.47 °C and 1,839 MiB on the first package batch, and 47.91 °C and 1,759 MiB on the middle pair. The two early exits were collector failures described above. The last batch exited normally. The running profile and r88 library were unchanged, with the same model process awake and the authenticated gateway smoke passing after the test.

## Cline compatibility

The real [Cline CLI](../client54/cline.py) ran with temporary state and a read-only disposable project on the Mac. A [single-use loopback adapter](cline_check.py) sent a synthetic task over SSH to the [guarded gateway client](cline_device.py). It held the response until the exact completion was confirmed, then replayed the SSE events to Cline. No actions, extra calls or project changes were allowed. Both [runs](../../results/2026-12-16/lab-92/cline.json) returned the requested marker and exited successfully.

| Gateway | Planner | Answer step | Answer input / output tokens | CLI elapsed |
| --- | ---: | ---: | ---: | ---: |
| Installed 1.10.1 | 6.88 s | 37.09 s | 11,106 / 22 | 57.06 s |
| Temporary 1.11.0 | 6.86 s | 36.66 s | 11,072 / 22 | 59.70 s |

Neither answer had a prompt cache hit. CLI elapsed includes startup, transport and screening. This verifies a real completion on each version. It does not measure streaming display latency or qualify unrestricted file edits. File reading, task resumption, the review panel and cancellation were checked separately with local scripted providers.

## Reproduce the checks

Run from the checkout root. The first two commands require no Jetson. The last three use disposable Cline settings, a local scripted peer and a local panel. Use Cline CLI 2.14.0, Caddy and Playwright on the Mac.

```sh
python3 -B -m unittest discover -s quality/stream92
python3 -B -m quality.stream92.report
python3 -B -m quality.client54.mock
python3 -B chat/check_cline.py
node chat/check_cline_review.cjs
```

For a supervised device replay, follow the [idle checks and one-second guard](../../AGENTS.md#run-jetson-experiments-safely). Require the reference profile and library hashes, no connected clients, no work in the slot and exclusive runtime lock. Keep the model awake, the gateway private and each output directory separate. Never run generated code. Check the exit status and telemetry, unchanged profile and gateway smoke after each trial.

- Stage [stream_sections.py](../../chat/stream_sections.py), [cases.py](cases.py) and [bench.py](bench.py) in a private stream92- directory under the runtime. Launch bench.py from that directory under the client monitor. It talks to the active owner gateway. A repeated CSS observation on the installed version is outside the recorded owner pairs.
- For the private package comparison also stage [package_check.py](package_check.py) and the locally built and digest-checked ga1a-1.11.0.pyz. Run package_check.py instead. It creates an isolated install and temporary gateway with an ephemeral key. Use `--middle` to run only the revised function pair. The owner process remains selected. Only one model workload is allowed at a time.
- For Cline stage [run-cline](run-cline) and cline_device.py in a fresh private directory of the same pattern, with package_check.py and the verified archive only for the package case. Check the transferred hashes. Run `python3 -B -m quality.stream92.cline_check DIRECTORY_NAME` from the Mac source root. Use the synthetic fixture only. The client's fake key never authenticates to the owner's API. The Jetson looks up the actual key locally.

The helper now accepts a change callback as well as the benchmark line threshold. The real timing runs used the threshold. The callback is covered by offline tests. All prompts, task variations and repeats here are development examples. A future comparison should use unseen, less repetitive modules, verify cross-section dependencies and include time spent waiting for a new request and rendering its answer.
