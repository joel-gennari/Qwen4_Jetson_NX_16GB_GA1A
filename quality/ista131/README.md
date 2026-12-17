# Round 131 · Full specialist regression

Hypothesis — The combined [four-row library](../../jetson/ista129/README.md) and [draft scheduler](../../jetson/ista130/README.md) preserve the 19/20 specialist 512 result across the original three banks. Run exactly the 20 guided one-example requests from Rounds 111, 112 and 114 in bank order with their original prompts, greedy settings, 2K context, Q8 depth four and cold cache. Use the [Round 127](../ista127/README.md) per-token counters to diagnose drafting. Record only totals and visible answer hashes. Retain neither proposals nor reasoning.

Pass only if both digit checks, all routes, counts, signals, stops, visible hashes, loaded libraries, dispatch, scheduler hits and restoration match expectations. Reuse an original grade only for an identical visible answer. Check the last six proposal totals against Round 126, since earlier rounds lack these counters. Exclude gaps between stream counters and mixed boundaries from phase attribution. Keep their proposals in the totals. A regression replay gives neither a new independent quality estimate nor paired performance evidence.

Use the [guarded procedure](../../AGENTS.md#run-jetson-experiments-safely) with the idle awake owner and attached gateway. Restore the original profile, running state, lock and gateway after the isolated trial. Abort at 75 °C or below 1,200 MiB available. Verify SSH, service, maps and ports. No changes to production.

## 18 December 2026 · All 20 answers matched

[Replay summary](../../results/2026-12-18/lab-131/fullcheck/summary.json) · [Original matched grades](../../results/2026-12-18/lab-126/matched.json) · [Paired speed comparison](../../jetson/ista130/README.md)

The combined build reproduced all 20 stripped visible answer digests, generated token counts, thinking signals, routes and stops. Both digit checks and the final six draft totals matched. The earlier first-attempt scores remain **ISTA 19/20 and GA1A 11/20** with the same one-example specialist 512 guidance. The scheduling error on `choose_jobs` remains. Only ISTA ran here. No new tasks were graded or answers executed.

| Stream segment | Accepted | Proposed | Acceptance |
| --- | ---: | ---: | ---: |
| Reasoning | 6,227 | 11,512 | 54.09% |
| Visible answer | 2,184 | 2,492 | 87.64% |
| Unclassified | 4 | 112 | 3.57% |
| Total | 8,415 | 14,116 | 59.61% |

[Counter accounting](bands.py) groups events with the same cumulative proposal count. A single four-proposal increment with one output type contributes to that phase. Missing steps and mixed groups remain unclassified. This recovers complete intervals on either side of a gap. Stream buffering can shift labels across a verification boundary. Reasoning accounted for 5,285 of 5,701 rejected proposals (92.7%). This is where improving draft accuracy would help most. Preserve depth four and the thinking allowance while investigating how often each draft position survives.

One instrumented replay generated 11,964 tokens in 296.12 seconds (40.40 tokens/s), taking 347.12 seconds with request overhead (34.47 tokens/s). No cutoffs. These times exclude setup and grading. Use Round 130 for paired speed claims on the six-task subset. Across the process the scheduler reused 3,470 of 3,538 eligible graphs. Startup took 25.07 seconds. Minimum available memory was 1,552 MiB and peak temperature 48.562 °C. Both exits were clean. SSH, the awake 32K boost72 service, r88 mapping, lock, ports and authenticated gateway passed after restoration.

## Reproduce

Run `python3 -B -m unittest discover -s quality/ista131` and `python3 -B -m quality.ista131.report results/2026-12-18/lab-131/fullcheck` for local checks. The report expects the sibling Round 130 receipts and the original banks. For a live repeat use `python3 -B -m quality.ista131.bundle "$scratch/replay131"` and the [Round 126 procedure](../ista126/README.md#reproduce-parity) with the pinned ista129/full and ista130/full libraries. Use fresh directories under the runtime. Launch from the runtime root with `nohup bash replay131/run fullcheck >replay131/launch.log 2>&1 </dev/null &` after the idle checks. Verify restoration before collecting verify.csv, 1.csv, 1.json, 1.jsonl, 1.hits, 1.exit and exit. Keep raw logs private.
