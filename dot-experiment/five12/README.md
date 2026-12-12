# Five-position IQ2 verification on SM87

**Hypothesis.** With four DFlash2 proposals the target often processes five positions. The [T7 dispatch](../round7/link.py) limits packed IQ2 projections to 2–4 positions. The [round 11 shared kernel](../round11/fused.cuh) permits only 128 threads. Extending these paths to five positions could lower the cost of the additional proposal. Keep earlier specializations, including the 128-thread kernel, unchanged.

The pinned SM87 MMVQ limit is eight positions for IQ2_XXS and IQ2_XS and seven for IQ2_S. Other upstream choices, including MMQ, can bypass MMVQ. Verify actual dispatch in a separate model trace. Five positions can also occur during prompt processing or edits.

## Acceptance and cost

[Round 11 shared selectors](../../results/2026-12-12/lab-11/model/summary.json) generated 2,808 tokens in 61.27 seconds. The [stock](../../results/2026-12-12/lab-11/model/1.jsonl), [tiles and sphere](../../results/2026-12-12/lab-11/model/4.jsonl) measurements contain 1,989 accepted of 2,448 proposed tokens, or 81.25%. The three initial tokens plus 816 full three-proposal rounds account for all 2,808 tokens. This implies about 75.09 ms per round. At fixed output, reaching 50 tokens/s requires at most 56.16 seconds or 68.82 ms per round with the same acceptance. With unchanged cost the steady-state acceptance needed is about 91.81%.

For four proposals and acceptance fraction *p*, the approximate step budget for 50 tokens/s is **20 × (1 + 4p) ms**. At 75% acceptance this gives 80 ms and at 80% it gives 84 ms. The six [T6 short coding cases at depth four](../../results/2026-12-12/lab-06/depth4/code.jsonl), excluding edits, had 1,388 of 2,043 proposals accepted (67.94%) and pooled 41.74 tokens/s. The [depth-three control](../../results/2026-12-12/lab-06/t6/code.jsonl) pooled 41.87. Outputs and token counts changed. These figures motivate a separate test on longer requests. They cannot predict a speed gain.

## Device probe and rollback

The [probe](probe.inc) compares each five-position specialization with the corresponding unmodified round 11 fallback. Fused IQ2_XXS uses the T6 arithmetic decoder as control and shared selectors with a new 160-thread bound as candidate. IQ2_XS and IQ2_S down use T6 as control and T7 arithmetic selectors as candidates. All have eight routes. Test 40 distinct experts and a separate padded layout with repeated and negative IDs. Require **368,640 finite bitwise matches** across both layouts. Time dense inputs with four warmup and 20 alternating measured pairs of eight launches, seed 121227. Qualify each path independently at ≥1% lower median. Discard standalone results on guard, parity or timing failure. Exiting the process is the rollback.

Follow [preflight and restoration](../../AGENTS.md#run-jetson-experiments-safely) and run the Mac checks first with `python3 -B -m unittest discover -s dot-experiment/five12`. Copy only build.py, probe.inc and score.py to a fresh directory under the runtime's dot-experiment. Requires the original round7/bench and round11/t11. With idle chat stopped, the experiment lock held and the CUDA paths configured, run each step from the runtime root under the guard. Inspect exits, telemetry and logs before advancing. Use a fresh directory for retries.

```sh
umask 077
d=dot-experiment/five12
nohup python3 -B tune/monitor.py "$d/build.csv" nice -n 18 python3 -B "$d/build.py" >"$d/build.log" 2>&1 </dev/null &
# Require Ready and successful exit
nohup python3 -B tune/monitor.py "$d/probe.csv" "$d/bench/probe" >"$d/probe.txt" 2>"$d/probe.log" </dev/null &
# Require complete and successful exit
python3 -B "$d/score.py" "$d/probe.txt"
# Only after qualification
nohup python3 -B tune/monitor.py "$d/link.csv" nice -n 18 python3 -B "$d/build.py" "$d/probe.txt" >"$d/link.log" 2>&1 </dev/null &
# After successful exit
(cd "$d/five" && sha256sum -c qualification.txt)
```

Use the private library only on an isolated server. Match depth four with and without the library first. Require identical answers, routes, stops, token counts and edit syntax trees at equal depth. Confirm enabled symbols `fused2048_five` and/or `t7_down_five` with a dispatch trace. Separately compare with the working depth-three profile on fresh coding, correctness and editing tasks, reporting cutoffs and memory. A change of depth can change outputs. Never execute timing answers. Keep the existing service and libraries intact and restore the saved profile.

## Device decision · 12 December 2026

[All 368,640 comparisons](../../results/2026-12-12/lab-12/five12/probe.txt) matched. The median fused projection fell from 584.110 to 468.764 µs, IQ2_XS down from 416.172 to 362.312 and IQ2_S down from 430.534 to 395.656. All three qualified for an isolated [depth-four comparison](../../jetson/five12/README.md).
