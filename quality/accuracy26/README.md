# Round 26 · Does greedy drafting reproduce Direct?

[Plan](PLAN.md) · [Source review](SOURCE.md) · [Measurements](../../results/2026-12-13/lab-26/summary.json)

**A one-token draft changed two answers, but both rewrites passed.** None of the four startup depths reproduced Direct byte for byte throughout. Depth one retained six solves on these selected tasks. The other depths lost one or two. Removing lookup changed none of the 32 primary pairs. The [greedy verifier](SOURCE.md) checks proposals against the target evaluated in that batch. We did not measure whether numerical differences or state handling caused any particular disagreement.

| DFlash2 startup depth | Changed vs Direct | Solves | Coding accepted / proposed | Edits accepted / proposed | Coding / edits tokens/s | Coding / edits seconds with grading |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [1](../../results/2026-12-13/lab-26/depth1.json) | 2 | 6/8 | 112 / 130 | 112 / 130 | 30.65 / 30.64 | 20.53 / 20.56 |
| [2](../../results/2026-12-13/lab-26/depth2.json) | 6 | 4/8 | 168 / 218 | 168 / 218 | 36.48 / 36.51 | 20.80 / 20.78 |
| [3](../../results/2026-12-13/lab-26/depth3.json) | 4 | 5/8 | 159 / 258 | 158 / 297 | 38.91 / 36.45 | 19.73 / 19.87 |
| [4](../../results/2026-12-13/lab-26/depth4.json) | 6 | 4/8 | 201 / 360 | 199 / 402 | 42.11 / 39.18 | 19.05 / 19.61 |

Direct made zero proposals and solved the same six throughout at 16.44–16.49 tokens/s, taking 27.45–28.51 seconds per group. All 32 primary Direct answers and eight default depth-four answers reproduced the Round 25 hashes. Every primary failure was a wrong answer. Depths two and four lost unique_frames and plateau. Depth three lost plateau alone. Depth one changed drift and stoppage at visible token 3. None gained a solve over Direct.

## Matched controls

The [eight repairs](prepare.py) each ran once per mode in each of four processes. Within each process we reversed the three-mode order on alternate tasks. All requests used Thinking off, greedy seed 1, an uncached 32K slot, physical batch 1,024 and 128 total output tokens. The primary comparison used a presence penalty of 1.5. The automatic edit route allowed lookup. The coding override disabled it. The [restricted Mac grader](../direct25/grade.py) required all 42 function checks and 40 caller checks after review of each synthetic answer.

Generation rates pool token counts over generation seconds. Time includes the eight requests and their grades, excluding separate tokenization, transfer, review, model load and service restoration. The matched comparisons describe this selection. Each startup depth was loaded only once, so thermal and order effects may affect comparisons between processes.

The first depth-two preflight ended before stopping boost. The exact failing check was not logged. We verified idle boost and repeated in a fresh directory. All four completed jobs exited zero with verified profiles, loaded library paths, lock release and healthy idle boost after each. Startup took 19–20 seconds per private process. Peak temperature was 49 °C and minimum available memory was 2,210 MiB.

## What changed in the answer?

At depth four, both drafting routes changed six of eight Direct answers. Two changes lost solves. Two rewrites passed every check in both forms. Two changed the number of checks passed while remaining wrong. The selected cases include both earlier Direct gains and four more known differences. Use the full [30-case comparison](../direct25/README.md#fresh-repairs) to interpret this deliberately enriched replay.

- **unique_frames** diverged at visible token 31. Direct closed the expression. Drafting added a condition requiring the duplicate to include the first item in the window. Both displayed examples passed, but the total fell from 82 to 71 out of 82.
- **plateau** diverged at token 13. Direct tested whether a run began and lasted at least the requested length. Drafting ignored that length and passed 66 of 82.
- **drift** and **stoppage** diverged at token 3 but kept both solves. **reserve** and **top_band** diverged at 6 and 11. Both stayed wrong. **empty_bins** and **fleet** matched.

The server re-tokenized each complete visible answer without adding special tokens. Positions are one-based, with the first extra token counted for a strict prefix. All 105 visible lengths agreed with the generated counts after allowing for one terminal token on normal stops. They localize differences in the final text. Identifying the actual verification round or winning logit would require instrumentation.

## Lookup and penalty controls

On plateau at depth four, the ordinary edit route reached a proposal width of 42 versus four on the forced coding route. It accepted 52 of 142 proposals versus 54 of 100. These are aggregate counts including DFlash2. A width above the configured DFlash2 limit confirms lookup, but does not measure the number of lookup tokens accepted. There was no difference in final answer on that pair. The [private router](../switch24/README.md) applied no positive per-request cap. The startup option `--spec-draft-n-max` controlled the actual DFlash2 width. The Direct requests used `qwen4_depth=0` and retained the draft model in memory.

[Zero-penalty diagnostic](../../results/2026-12-13/lab-26/depth4.json) on unique_frames, plateau and drift at depth four. All three answers still differed between Direct and coding, at tokens 31, 73 and 3. Both drafting routes matched. Each mode solved two of three. The extra condition in unique_frames became redundant and the answer passed. Direct hit the 128-token limit on plateau, where both other modes stopped with a wrong answer. Neither prompt lookup nor a nonzero presence penalty is necessary for disagreement.

## Can the existing session reproduce depth one?

**Keep automatic drafting.** On [six new repairs](new_cases.py), limiting verification to one token changed three answers and solved the same five. The [follow-up criterion](CAP.md) required an additional solve and no reduction in verified fixes per hour. The cap missed both.

The private server loaded at depth four for [14 alternating pairs](../../results/2026-12-13/lab-26/cap.json). Only the second setting added `qwen4_depth=1`. This limits the proposals reaching verification, including lookup, while DFlash2 still computes its four-token block. We checked each answer against 82 cases. A [second implementation](test_cap.py) confirmed all 492 expected outcomes on the new tasks before dispatch.

| Sample | Edit setting | Solved | Accepted / proposed | Generation tokens/s | Request + grading |
| --- | --- | ---: | ---: | ---: | ---: |
| Selected replay | Default | 4/8 | 199 / 402 | 38.91 | 20.76 s |
| Selected replay | Cap one | 6/8 | 112 / 130 | 30.23 | 20.97 s |
| New repairs | Default | 5/6 | 169 / 280 | 43.67 | 15.18 s |
| New repairs | Cap one | 5/6 | 105 / 121 | 29.95 | 17.30 s |

All eight capped answers matched the startup depth-one edit hashes and grades. All eight ordinary answers matched depth four. On the new tasks calm, runner_up and ping changed at visible tokens 3, 5 and 42 while passing all checks. Both settings failed latches with the same operator precedence error when testing parity of the final occurrence. No cutoffs or format failures. The [new comparison](../../results/2026-12-13/lab-26/cap_summary.json) gave 1,186 versus 1,041 verified repairs per hour. The guard recorded 49.156 °C and at least 2,100 MiB available. The job exited zero and restored healthy idle boost with the original libraries.

The eight replays support using a request cap to investigate verification width without reloading. They do not establish equivalence on other prompts. For a causal test, compare target scores, sampler history and checkpoint state at a matched prefix as described in the [source review](SOURCE.md). Keep these six repairs out of future independent comparisons.

## How to reproduce

Replay from the repository root without a model or generated code.

```sh
out=results/2026-12-13/lab-26
shasum -a 256 -c "$out/frozen.sha256"
python3 -B -m unittest discover -s quality/accuracy26
python3 -B -m quality.accuracy26.report | diff - "$out/summary.json"
```

For live reproduction, follow [preflight and isolation](../../AGENTS.md#run-jetson-experiments-safely). This pauses normal chat. Require the pinned installation and idle, verified boost. Render the synthetic inputs privately with `python3 -B -m quality.accuracy26.prepare > requests.json` outside Git, using the repository root on Python's module path. SHA-256 should be `9b3aead57e73b141f080863d6dcb204b3202c8c6a03d3b56310aa9a147d090ff`. Copy that file, [run](run), [sweep.py](sweep.py), the unchanged [client.py](../direct25/client.py) and a verified [Round 24 library](../switch24/README.md#control-checks-on-the-jetson) to a new private directory under the runtime root.

From the runtime root in Bash, set `d` to its relative directory name. Check the copied scripts and both safety helpers against the frozen hashes and verify the library digest. Start one job at a time.

```bash
umask 077
sha256sum "$d"/{run,sweep.py,client.py,requests.json,libllama-server-impl.so} round12/isolate tune/monitor.py boost.sha256 >"$d/manifest"
width=4
nohup bash "$d/run" "$d-$width" "$width" >"$d/dispatch$width" 2>&1 </dev/null &
```

Inspect the dispatch log, DFlash startup width, exit zero, slot counters, telemetry, library paths, lock release, closed test port and restored healthy idle boost. Repeat the checks and launch for widths 1, 2 and 3, in order, with fresh destinations. Keep logs on the Jetson. Collect only `exit`, `guard.csv`, `load`, `rows.jsonl`, `answers.private` and `tokens.private` into a separate private Mac directory per run. After reviewing every synthetic answer as text, run `python3 -B -m quality.accuracy26.grade REVIEWED OUTPUT` for each, saving the four results as `depth4.json`, `depth1.json`, `depth2.json` and `depth3.json` in a new folder. Supply that folder to `python3 -B -m quality.accuracy26.report`. Only counts, hashes and timings belong in Git.

### Follow-up reproduction

Verify `shasum -a 256 -c "$out/cap.sha256"`. Prepare a separate fresh directory on the Mac with the same three scripts. The [patch](cap.patch) changes only the private client and sweep. Leave the source scripts untouched.

```sh
tmp=$(mktemp -d)
cp quality/direct25/client.py quality/accuracy26/run quality/accuracy26/sweep.py "$tmp/"
patch -d "$tmp" -p0 < quality/accuracy26/cap.patch
python3 -B -m quality.accuracy26.new_cases > "$tmp/requests.json"
shasum -a 256 "$tmp"/client.py "$tmp"/sweep.py "$tmp"/requests.json
```

The expected digests, in order, are

```text
17744ee6af13b6d85ba759f92d856579be6958bf15683bed47aa2f12e60b9501
498ae61609e0e81226fe31634d9e060b5a0170d0bf60f8ce64d37658de353df3
8cf91a6e4326f61698a2b13a73f8d7225a0aa4a432aa5dd5b1422d04ff2aaf99
```

Repeat the same isolation and restoration procedure with the patched files, new requests and a fresh Jetson directory at width four. After private review run `python3 -B -m quality.accuracy26.cap RESULTS REVIEWED`. RESULTS must contain the four startup runs. This writes `cap.json` once and prints the summary. To replay public grades only, use `python3 -B -m quality.accuracy26.cap | diff - "$out/cap_summary.json"`.
