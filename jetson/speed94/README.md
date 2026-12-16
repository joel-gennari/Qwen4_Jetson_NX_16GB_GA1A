# Round 94 · Verification throughput after 1.13.0

Run the [Round 84 comparison](../speed84/PLAN.md) unchanged except for three fresh function signatures and three fresh dependent caller choices with 128 tokens each. Freeze the [questions and expected choices](check.py) before dispatch. The six development timing prompts are reused. More space for a caller answer does not relax the exact A/B requirement. No execution of answers. This is a delivery and speed screen, not qualification to replace the installed engine.

Hypothesis: four rows per warp reduce repeated activation work by about 1 ms per pass. Compare down72 to the original [four-row build](../../dot-experiment/group84/README.md) in AB, BA, AB order under the same r6 router, 32K slot, MAXN, depth four, no prompt cache, greedy seed 1. Use all [Round 71 gates](../speed71/PLAN.md) and require three correct and identical caller completions with matching prompt, output and draft counts. Stop on guard, dispatch or replay failure. Keep generated content private. Restore the reference server, r88 and prior gateway state on exit. Preserve the release and boot settings.

## Project Chat check

After restoring the normal r88 gateway, use the installed 1.13.0 Project Chat document handler on one idle board. Compare three whole files against the corresponding user-selected paragraphs in AB, BA, AB order. The [fixture](passage.py) supplies known boundaries and rejoins the untouched prefix and suffix. This simulates a selection, which the 1.13.0 interface does not offer. The same instructions and formats go to the same handler with prompt reuse disabled for both arms. The handler timers exclude the browser, SSH and HTTP front end.

Require an exact full-file result after reassembly and lower time on every pair before considering this for future user-selected edits. Record counts and times even on a mismatch. A shorter job can finish sooner at a lower output rate. No automatic scope selection, execution or writes to the source. Keep the current editor as the control.

## Reproduce

From the source root, run the offline suites before any live work.

```sh
python3 -B -m unittest discover -s jetson/speed84
python3 -B -m unittest discover -s jetson/speed94
```

Use the [device procedure](../../AGENTS.md#run-jetson-experiments-safely) and [Round 84 launcher](../speed84/run) with a fresh bundle from `python3 -B -m jetson.speed94.check NEW_DIRECTORY CANDIDATE_DIRECTORY_NAME`. The candidate digest is pinned to the [original build receipt](../../results/2026-12-16/lab-84/link/qualification.txt). Verify both manifests, owner state and slot first. The launcher restores the model only. Record and stop the idle owner gateway separately and restore it after the trial lock is released. Verify the live libraries, profile, idle slot and authenticated access before collecting counters. Keep the six server logs private.

The separate [passage comparison](passage.py) needs the installed version's current directory, the idle 8094 server, trial lock, a fresh private output directory and one-second client guard. Pass the absolute script path to Python with `--live` only in that supervised setting. It uses an in-memory instance of the installed handler and does not attach to an owner's chat.

## Decision · 17 December 2026

**Keep boost72.** The [six long jobs](../../results/2026-12-17/lab-94/comparison/summary.json) all finished generation faster on the four-row candidate. The 5,647 tokens took 107.533 vs 106.227 generation seconds, a throughput gain of 1.23%. The candidate failed the three-caller requirement. Both builds gave identical replies to all three caller checks but only one passed the single-letter contract. The two failures stopped normally after 65 and 58 tokens. The saved hashes do not establish whether the longer responses chose the right answer. Keep these cases out of future independent tests.

| Measure | boost72 | Four rows |
| --- | ---: | ---: |
| Long generation tokens/s | 52.51 | 53.16 |
| Long tokens/s including prompt and request | 49.37 | 49.95 |
| Median time to first text, seconds | 1.094 | 1.100 |
| Short generation tokens/s | 51.05 | 51.69 |
| Edit generation tokens/s | 58.36 | 59.27 |
| Fresh function generation tokens/s | 50.82 | 51.40 |
| Peak temperature, °C | 47.875 | 48.000 |
| Minimum available RAM, MiB | 2,037 | 2,055 |

All 32 primary hashes, routes, stops and token counts matched, including the known groups and bisect cutoffs. Three new functions parsed on each build. The timing results do not measure functional correctness. No generated code ran. All six guarded launches exited cleanly. The restored boost72 server loaded r88 and the enabled gateway passed authenticated and unauthenticated checks.

### Cost of a pass

The 1,464 passes kept 4,177 of 5,856 proposals on both builds. Including six initial tokens, that is 3.8572 outputs per pass. The candidate reduced pass cost from 73.452 to 72.559 ms. At this yield, 60 tokens/s needs 64.287 ms per pass. Alternatively, at unchanged candidate cost it needs 83.74% accepted instead of 71.33%. Each estimate holds the other variable fixed. Changing the draft can change both. See the [physics review](../../BARE_METAL.md#what-remains-after-the-signed-release).

### Editor latency

[Three small changes](../../results/2026-12-17/lab-94/document.jsonl) on restored boost72 matched the exact expected whole documents on both paths. The selected text finished earlier on all three pairs. Total handler time fell 64.8% from 10.266 to 3.613 seconds. New input dropped from 633 to 321 tokens, generated output from 355 to 43. Input processing took 4.728 vs 2.875 seconds and generation took 5.513 vs 0.722 seconds. Capacity and counting together took only 9.9 vs 7.0 milliseconds across the three edits. Keep exact counting. Peak 46.062 °C, minimum 2,133 MiB available.

Whole-file generation alone reached 64.39 tokens/s on these high-overlap edits. Passage generation reached 59.53 tokens/s. Sending less text saved time despite the lower rate. Neither result measures sustained new-code generation. The input was synthetic and the selections were known. Do not extrapolate to arbitrary documents. The [browser check](../../chat/check_documents.cjs) separately verified two consecutive edits in a real selection with unchanged surrounding text, including a second occurrence of the original word.

Recompute the two reports from the repository root.

```sh
python3 -B -m jetson.speed94.check results/2026-12-17/lab-94/comparison
python3 -B -m jetson.speed94.passage --report results/2026-12-17/lab-94/document.jsonl
```
