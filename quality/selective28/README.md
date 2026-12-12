# Round 28 · Where does Direct decoding help?

[Plan](PLAN.md) · [Per-request measurements](../../results/2026-12-13/lab-28/records.json) · [Summary](../../results/2026-12-13/lab-28/summary.json)

**Keep automatic drafting.** On these four deliberately selected Short repairs, switching to Direct only for the answer lost one solve. Direct reasoning followed by ordinary drafting reproduced all four full Direct answers, including both regressions. It saved 6.8% of total time versus full Direct, below the 10% threshold. Neither switch qualified for independent validation or deployment.

| Direct decoding used for | Solved | Wrong | Generation tokens/s | Median time to first answer text | Requests + grading | Verified fixes/hour |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Neither phase (automatic) | 2/4 | 2 | 35.00 | 16.80 s | 71.66 s | 100.48 |
| Answer only | 1/4 | 3 | 29.73 | 16.77 s | 81.94 s | 43.93 |
| Reasoning only | 1/4 | 3 | 17.24 | 33.68 s | 146.13 s | 24.64 |
| Both phases | 1/4 | 3 | 16.02 | 33.63 s | 156.75 s | 22.97 |

All 16 requests ended normally with no format failures. The eight controls matched the [Round 25](../direct25/README.md) visible-answer hashes and grades. The two historical function repairs required 110 checks apiece including the unchanged partner and caller. Each return-line repair required 82 checks including its caller. The restricted Mac worker graded the synthetic code after manual review. Rates pool generated tokens including reasoning over total generation seconds. Total time includes every request and its grading, excluding build, load, restoration, transfer and manual review.

| Mode | Accepted / proposed before boundary | Accepted / proposed after boundary |
| --- | ---: | ---: |
| Automatic | 1,291 / 3,059 | 256 / 472 |
| Direct answer | 1,291 / 3,059 | 0 / 0 |
| Direct reasoning | 0 / 0 | 264 / 711 |
| Full Direct | 0 / 0 | 0 / 0 |

## What changed in the repairs?

- **delay_refund** needed a clerk availability time. Direct reasoning and full Direct produced the same queue simulation. Automatic and Direct answer both compared arrival time with the index. Only the queue simulation worked.
- **basins** needed a count. Both requests with ordinary reasoning produced the same answer. Both with Direct reasoning added indices instead of counting positions. The boundary came at generated token 394 with ordinary reasoning and 513 with Direct reasoning, so a fixed 512-token switch would have missed the earlier answer.
- **slow_lane** needed the longest consecutive run. Automatic alone handled separated stretches. Switching only the answer to Direct produced a different expression that still counted across gaps and could fail on an empty input. The two requests with Direct reasoning matched one another.
- **spare_keys_shelf** needed the number of shared IDs at each cut. Both requests with ordinary reasoning built the right-hand counts from only the last item. Both with Direct reasoning counted each cut at most once. None passed all checks.

Generated-token positions and counts cannot establish identical reasoning, which was never collected. This diagnostic measures final code and behavior under the specified settings. The examples were selected for historical disagreement. They do not estimate accuracy on new projects.

## Trial checks

The first private build exited 1 before inference because Ninja was absent from the noninteractive PATH. Its guard recorded 45.125 °C peak and 13,003 MiB minimum available. The original service was healthy on restoration. The same job inputs ran again in a new directory with the existing tools on PATH. No installation or source changes were needed.

The derived server-context source SHA-256 was `615e8818de8d9144394c728c6726e103e974c1fc007be6694ec8957415d1b863`. The guarded build produced library `12280fca1599771d47f16f62fd833f0444286f0b70323ea0f0110f5ab565ca32`. Process maps showed the expected private server library and qualified CUDA, sampler and target libraries. Startup took 21 seconds after compilation.

The successful job exited zero after 16 requests. Across 507 guard samples the peak was 50.25 °C and minimum available memory 2,063 MiB. The saved profile, boost hashes, loaded paths, lock release, closed test port, SSH and healthy idle chat were verified after restoration. The live requests needed no draft clipping. A [local C++ test](test_selective.py) exercises the clipping fragment with the delimiter in each candidate position and absent. The deployed server and profiles remain unchanged.

## What switched

The [private build](build.py) derives from the [Round 24 switch](../switch24/README.md). It changes the slot's allowance for proposals when processing the first generated `</think>` token. The [client](sweep.py) verifies that the deployed tokenizer maps this delimiter to the single ID 248069. Each response has a separate streamed reasoning signal and a counted boundary. We kept only the final synthetic answers privately.

- **Automatic** runs with the ordinary draft and edit lookup settings. **Direct** suppresses proposals throughout with `qwen4_depth=0`.
- **Direct answer** sets `qwen4_phase="answer"`. It allows ordinary proposals while reasoning. If a draft includes the delimiter, truncate that candidate list just before it. The verifier samples one extra token after a fully accepted draft. This clipping lets that extra token be the closing delimiter and prevents an extra speculative answer token. The slot disables proposals once the delimiter is emitted.
- **Direct reasoning** sets `qwen4_phase="reasoning"`. It starts with proposals disabled and restores the ordinary allowance as soon as the delimiter is emitted.

These options are confined to a private Short-only test server. All four modes use the same process, 32,768-token slot, 1,024-token physical and logical batches, depth-four Q8 DFlash2, automatic edit routing, greedy seed 1, presence penalty 1.5, zero cached tokens and 512 reasoning tokens within 1,536 total. DFlash2 stays loaded in every arm. A single request covers both phases.

`boundary` is the one-based token number of the closing delimiter. `before` and `after` count draft rounds, proposals reaching verification and acceptances by the phase in which the round started. In automatic mode an entire round containing the boundary is charged to the earlier phase. `trim` counts discarded candidates separately. The client requires positive proposal and round counts in each enabled phase and zeros everywhere disabled. It cross-checks the whole request against API timings. Aggregate counts include lookup.

## Recheck the published measurements

From the repository root on the Mac, these checks need no model, private answers or generated code.

```sh
out=results/2026-12-13/lab-28
shasum -a 256 -c "$out/frozen.sha256"
python3 -B -m unittest discover -s quality/selective28
python3 -B -m quality.selective28.report | diff - "$out/summary.json"
```

## Repeating the experiment

Follow the [privacy rules](../../PRIVACY.md) and [Jetson isolation procedure](../../AGENTS.md#run-jetson-experiments-safely). The job pauses normal access and requires idle verified boost and the pinned Ninja build. Use fresh private directories. From the Mac root, render the four synthetic requests with the original private Round 23 directory containing `next.jsonl` and `first/`.

```sh
umask 077
python3 -B -m quality.selective28.prepare "$prior" "$job"
(cd "$job" && shasum -a 256 *)
```

Check `requests.json` SHA-256 against `bdf16b6866f833735b3eabb1b9c124302a2c7af75a93f09dacd70f8649ebc8c2`. Copy only the prepared files into a fresh private directory directly under the Jetson runtime root. Set `d` to its relative directory name. Verify the copied hashes before dispatch. In Bash from the Jetson runtime root, include the existing Ninja installation on PATH.

```bash
umask 077
export PATH="$HOME/bonsai/tools/bin:$PATH"
ninja --version
sha256sum "$d"/{base.py,build.py,client.py,requests.json,run,sweep.py} round12/isolate tune/monitor.py >"$d/manifest"
nohup bash "$d/run" "$d-out" >"$d/dispatch" 2>&1 </dev/null &
```

The runner uses the existing lock, idle check, private build and guarded process group. Inspect dispatch, exit, telemetry, phase logs and loaded libraries. Verify restored boost, hashes, port closure and lock release. Keep logs on the board. Collect only `exit`, `load`, `library.sha256`, `guard.csv`, `rows.jsonl` and `answers.private` to a new private Mac directory. Review all synthetic final answers and original partners manually before using the restricted Mac worker.

```sh
python3 -B -m quality.selective28.grade "$reviewed" "$prior" "$fresh/records.json"
python3 -B -m quality.selective28.report "$fresh/records.json"
```
