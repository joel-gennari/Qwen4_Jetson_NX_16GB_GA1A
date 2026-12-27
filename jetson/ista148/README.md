# Round 148 · Full five-layer ISTA at 128K

**The five-layer configuration solved all 23 regression tasks at both batch 256 and 288 and passed all three near-limit checks.** Batch 288 averaged 30.04 generation tokens/s. Keep 64K Quick as the installed default. The 128K configuration remains a lab profile. It has a small RAM margin and did not meet the speed target.

## Try native 128K

This is a temporary benchmark on a prepared Jetson Orin NX 16 GB. The installed model menu still offers ISTA 32K and 64K. The trial starts its own 131,072-token process, runs synthetic requests and restores the resident service. It does not install a 128K chat profile. See the [memory checks](#memory-checks-on-28-december) before deciding whether to run it.

### Verify the saved results offline

From the repository root, run these checks without a Jetson or model weights.

```sh
python3 -B -m unittest discover -s jetson/ista148
python3 -B -m jetson.ista148.report
python3 -B -m jetson.ista148.paired
```

### Prepare the benchmark on the workstation

Start with batch 256 for more memory headroom. To compare long-prompt processing, repeat in a fresh directory with 288. Both settings use five CPU-mapped expert layers, Q8 KV, two checkpoints and the current draft and router. The number passed to the bundle command selects the batch size. Both use 128K context.

```sh
work=$(mktemp -d) && python3 -B -m jetson.ista148.bundle "$work/bundle" 256
```

### Run on a verified idle reference board

The remaining steps temporarily take the gateway offline. They require authorised downtime, the [resident ISTA installation](../../ga1a_os/ISTA_RESIDENT.md), the matching weights and optimised libraries, the signed boost72 fallback and key-based SSH via the `jetson` alias. A source checkout alone cannot serve the model. Follow the [device checks](../../AGENTS.md#run-jetson-experiments-safely). Stop here if the owner differs, a check fails or another job is active.

```sh
ga1a doctor
ssh jetson 'cd ~/.local/share/ga1a-ista/current && python3 -IB ga1a_os/ista_resident.py status'
ssh jetson 'cd ~/qwen4 && ./qwen4 status && sha256sum --quiet -c boost72.sha256'
```

Expect ISTA 64K ready, the gateway ready and Qwen4 stopped. In the same workstation shell, copy only the generated bundle and launch it detached. Keep the printed directory path for reconnecting.

```sh
lab=$(ssh jetson 'umask 077 && mktemp -d "$HOME/ista148.XXXXXXXX"') &&
  test -n "$lab" &&
  printf 'Trial directory %s\n' "$lab" &&
  scp -r "$work/bundle" "jetson:$lab/" &&
  ssh jetson "cd '$lab/bundle' && bash -se" <<'END'
umask 077
test ! -e events
nohup bash run >events 2>errors </dev/null &
echo "$!"
END
```

### Check progress and restoration

If the workstation disconnects, set `lab` to the printed path in a new shell. Check the existing job before starting another one.

```sh
ssh jetson "cd '$lab/bundle' && tail -n 5 events && if test -f exit; then cat exit; else tail -n 5 errors; fi"
```

Wait for the exit file. A completed run should end with `{"restored": true}` and exit code zero. Check the three lookup rows for `"exact": true`. The runner records coding answers for [separate local grading](#reproduction). A zero exit alone does not establish coding accuracy. Keep the private outputs outside Git.

```sh
ga1a doctor
ssh jetson 'cd ~/.local/share/ga1a-ista/current && python3 -IB ga1a_os/ista_resident.py status'
```

Verify that the authenticated gateway is ready again with 65,536 context. If restoration fails, check the [owner recovery procedure](../../ga1a_os/ISTA_RESIDENT.md) before another run.

## Test design

The [eight-task development screen](../ista147/README.md#five-layer-follow-up) stopped on speed. Here the [runner](screen.py) completes all three blocks without that speed cutoff. The accuracy target was at least the previous 64K control's 21 solves, complete answers and exact retrieval on a fresh prompt, an edited ending and a repeat. The speed target was at least 95% of 33.72 tokens/s, or 32.034 tokens/s. The memory guard stops below 1,200 MiB available or at 75 °C. Require 1,300 MiB available for acceptance. The switch and experiment locks, idle check, library and weight verification, isolated loopback key and restoration follow the [device procedure](../../AGENTS.md#run-jetson-experiments-safely).

The 128K trials used the reference Orin NX 16 GB in MAXN, native 131,072 slots, Q8_0 main and index keys and values where present, two checkpoints, five CPU-mapped expert layers (32, 33, 36, 38 and 39), CUDA 129, engine 130, router 134, IQ2_S with BF16 table, Q8 DFlash2 at depth four and n-gram speculation. The target and draft CUDA weight buffers were 9,747.55 and 400.71 MiB, plus 1,700 MiB for target attention and index KV. No HorizonKV. No changes to either installation.

The [frozen Round 144 benchmark](../ista144/README.md) uses 20 short repairs and three two-file projects. One cold first attempt, greedy, seed one and zero presence penalty. Thinking and total budgets are 512 and 1,024 for repairs, 4,096 and 5,120 for projects. Grades are bound to task and answer hash. New synthetic answers were inspected locally and graded with the restricted grader. No project code was executed on the Jetson. All tasks have been used before. The coding inputs fit 64K. They do not establish accuracy on 128K coding jobs.

## Results on 27 December 2026

| Configuration | Short | Two-file | Generation tokens/s | Total request s | Min available MiB |
| --- | ---: | ---: | ---: | ---: | ---: |
| [64K three layers, prior control](../ista147/README.md) | 18/20 | 3/3 | 33.72 | 533.73 | 1,503 |
| [128K six layers, prior trial](../ista147/README.md) | 12/20 | 3/3 | 28.82 | 627.23 | 1,574 |
| [128K five layers, batch 256](../../results/2026-12-27/lab-148/256.json) | 20/20 | 3/3 | 29.78 | 615.89 | 1,364 |
| [128K five layers, batch 288](../../results/2026-12-27/lab-148/288.json) | 20/20 | 3/3 | 30.04 | 599.24 | 1,331 |

Rates divide total generated tokens by summed generation seconds. Request time includes input counting, prompt processing and generation. Loads, grading and the separate long prompt are excluded. Memory includes the near-limit trial. The control comes from Round 147. The change in placement can alter the model's output. The apparent improvement on a development set needs independent confirmation.

At batch 256, 10,447 of 16,348 proposed draft tokens were accepted. The highest temperature was 51.468 °C. The 130,027-token synthetic configuration lookup reported the three codes correctly in 693.404 seconds. An edit to the final code reused 129,771 tokens in 4.530 seconds. An exact repeat reused 130,023 in 2.470 seconds. Both require the same active slot. A 1,024-token reply budget was reserved.

Batch 288 accepted 10,339 of 16,000 draft tokens and peaked at 51.531 °C. Its 130,027-token request took 605.835 seconds, down 87.569 seconds from batch 256 on this single comparison. Changing the ending took 4.151 seconds with 129,771 cached tokens. Repeating it took 2.197 seconds with 130,023 cached. All three answers matched. The detached runner finished and restored the authenticated 64K service while the workstation was away.

The 20 short repairs produced identical answer hashes at 256 and 288. Short generation rates were 30.40 and 30.39 tokens/s. The three two-file answers changed, all still passed, and batch 288 generated 195 fewer tokens. This changes overall elapsed time. The two full sweeps do not establish a generation speed improvement.

## Memory checks on 28 December

A separate [timing runner](timing.py) scheduled three alternating pairs. Each arm starts cold, replays page_chunks, fill_samples and highlight, then processes 19,189 tokens with a three-code lookup. It checks the 1,300 MiB acceptance floor after closing each server. Available RAM varies with workload and checkpoint creation. A full 128K pass alone is insufficient to establish safety for smaller inputs.

| Batch | Checkpoints | Minimum MiB | Prompt processing s | Outcome |
| ---: | ---: | ---: | ---: | --- |
| [256](../../results/2026-12-27/lab-148/guard.json) | 2 | 1,267 | 95.22 | Stopped before the other arm |
| [256](../../results/2026-12-27/lab-148/guard-one.json) | 1 | 1,311 | 95.08 | Passed this screen |
| [288](../../results/2026-12-27/lab-148/guard-one.json) | 1 | 1,284 | 82.62 | Stopped after the first pair |
| [192](../../results/2026-12-27/lab-148/guard-192.json) | 2 | 1,284 | 102.81 | Stopped before the full bank |
| [128](../../results/2026-12-27/lab-148/guard-128.json) | 2 | 1,296 | 113.99 | Stopped before the full bank |

These five runs matched the reference coding answers and generated token counts, and each returned the correct lookup. The first run reached its minimum at the end of the lookup as a second checkpoint was created. Reducing the count to one did not provide enough margin at batch 288. This setting also has no near-limit reuse qualification. The one-second hard guard never tripped in these runs. The acceptance failures are retained separately from the full benchmark. The longer timing study ended before completing three pairs.

## Matched short-task speed

The [coding-only check](../../results/2026-12-27/lab-148/coding.json) held two checkpoints and five-layer placement fixed. The three pairs ran 256/288, 288/256 and 256/288 on page_chunks, fill_samples and highlight. All 18 requests matched the earlier batch 256 answer hashes, input sizes and generation lengths. Both arms generated 5,733 tokens in total. Batch 256 reached 29.02 tokens/s in 227.72 seconds of request time. Batch 288 reached 29.00 tokens/s in 227.99 seconds. Minimum available memory was 1,384 and 1,371 MiB respectively. Both peaked at 47.5 °C. The difference is too small to recommend a generation change. The single long-input timing gain is worth further study if checkpoint memory can be reduced.

Both installations were preserved. After the final trial the resident status and authenticated gateway checks confirmed ISTA 64K. The original boost72 manifest verified and Qwen4 remained stopped.

## Reproduction

Use a fresh private local directory and a new private Jetson directory outside the installed runtimes for each trial. Follow the [guarded device procedure](../../AGENTS.md#run-jetson-experiments-safely) with authorised idle downtime. Build the bundle with `python3 -B -m jetson.ista148.bundle NEW_DIRECTORY PROFILE`. The full sweeps use 256 and 288. The profiles timing and timing-one request the alternating mixed workload with two and one checkpoints respectively. Profiles 192 and 128 run the mixed screen before the full bank. The coding profile isolates matched short requests. Run the bundled run script detached with stdout redirected to events, stderr to errors and stdin closed. An interrupted SSH connection does not end this runner. Inspect exit, restoration, log dispatch and monitor samples before continuing.

Keep raw events and replies private. For a completed full sweep, copy events to raw and the per-block private answers to their matching folders outside Git. Use `python3 -B -m jetson.ista147.collect prepare FOLDER` and `python3 -B -m jetson.ista148.review FOLDER`. Inspect new synthetic answers before supplying the exact review digest to that review command. Collect only the batch, microbatch and 10-layer cache allocation lines into buffers, each prefixed by its block directory and a colon. For the timing checks include the checkpoint setting. The [full report](report.py) and [timing checks](paired.py) validate the saved totals against the frozen inputs, reviewed answer digests, cache sizes, drafting activity, dispatch and restoration. Evidence is grouped under the initial trial date.

Run `python3 -B -m unittest discover -s jetson/ista148`, `python3 -B -m jetson.ista148.report` and `python3 -B -m jetson.ista148.paired` to verify the committed results without accessing the board.
