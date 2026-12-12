# Round 25 · What changed when drafting stopped?

**On the same 32K process, switching off proposals recovered one of the two historical gains. A smaller physical batch recovered the other on a separate 32K control.** In a separate test with Thinking off, Direct kept all 17 ordinary solves and added two on 30 new Python repairs. On six of those projects with Short, it lost two solves. The longer wait reduced verified repairs per hour in both groups. Keep drafting as the default and check a Direct retry against independent tests.

[Protocol](PLAN.md) · [Historical pairs](../../results/2026-12-13/lab-25/history.json) · [Fresh pairs](../../results/2026-12-13/lab-25/fresh.json) · [Summary](../../results/2026-12-13/lab-25/summary.json)

## What the two old examples show

[Round 23](../norm23/README.md#direct-decoding-fallback) reported 10/12 versus 12/12 full projects. It changed the runtime as well as drafting. This replay isolates the two differing Short corrections on the [private 32K server](../switch24/README.md). Each matched request changes just one field, from omitted to `qwen4_depth=0`. The draft model stays loaded, the route remains edits and the slot log confirms zero proposals and zero verification rounds. Default proposed 996 and 955 tokens respectively. Both ordinary final answers matched the original boost hashes exactly. Neither Direct final answer matched the earlier 4K hash.

| Historical task | Mode | Repaired function | Unchanged partner | Caller | Request |
| --- | --- | ---: | ---: | ---: | ---: |
| delay_refund | Default | 2/29 | 54/54 | 5/27 | 20.34 s |
| delay_refund | Direct | 29/29 | 54/54 | 27/27 | 38.12 s |
| spare_keys_shelf | Default | 2/29 | 54/54 | 1/27 | 19.24 s |
| spare_keys_shelf | Direct | 9/29 | 54/54 | 13/27 | 46.24 s |

Direct tracked when the clerk next became available. That fixed the queue. For the second problem it counted one per cut with any shared ID, missing cases with several shared IDs at a cut. The old 4K run counted each shared ID. These two examples were selected because of the earlier gains. The other seven corrections were outside this replay, so there is no new score out of twelve.

## Separating the draft model from the batch size

The [first follow-up](../../results/2026-12-13/lab-25/plain.json) removed DFlash2 at startup and kept edit lookup configured with zero proposals. Both answers matched resident Direct byte for byte. Peak temperature was 48.75 °C with at least 3,292 MiB available.

The [second follow-up](../../results/2026-12-13/lab-25/small.json) changed the physical batch from 1,024 to 128 while keeping the logical batch at 1,024. The 385-token prompt for **spare_keys_shelf** now crossed multiple physical batches. The final answer exactly matched the old 4K digest and passed 110/110 in 41.41 seconds of request time. Peak temperature was 48.38 °C with at least 3,525 MiB available.

This reproduces that answer without the old 4K limit or custom target library. Batch size is a plausible contributor. The smaller-batch test ran first in a new process, while the larger-batch control ran after the queue problem, both with zero cached tokens. One replay cannot distinguish all numerical or order effects. The specific kernel responsible remains unknown. Next check 128 with DFlash2 loaded and alternate batches on new projects before considering changes. All four jobs exited successfully and restored healthy, idle boost with its original libraries.

## Fresh repairs

Each [synthetic project](cases.py) has a broken metric and an unchanged caller that subtracts its results on two partitions of the input. The patch replaces one return line. Every task includes a reported failure and a passing example on a deliberately broken implementation. These are standalone correction requests, with no preceding model call to pay for. They are narrower than the historical full-function repairs.

The [independent references](test_reference.py) agreed on all 2,460 frozen outcomes and a further 32,760 comparisons on small inputs. The latter validate the gold answers only. After reviewing final answers as text, we reconstructed both files and ran the restricted Mac worker on two displayed examples, 40 withheld function cases and 40 additional caller cases. Each project needs all 82 checks, including exact result type and unchanged arguments. A cutoff or rejected format gets no credit. The worker nests the repaired function inside the caller without importing the candidate.

| Thinking | Drafting | Solved | Wrong | Format | Generation tokens/s | Request + grading | Verified/hour |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Off | Default | 17/30 | 12 | 1 | 42.22 | 67.20 s | 911 |
| Off | Direct | 19/30 | 10 | 1 | 16.41 | 100.52 s | 680 |
| Short | Default | 5/6 | 1 | 0 | 34.47 | 87.20 s | 206 |
| Short | Direct | 3/6 | 2 | 1 | 15.99 | 206.39 s | 52 |

Direct was slower in all 30 Off pairs. Ten final answers differed between modes. The two extra Off solves were **plateau** and **unique_frames**. The former needed to count equal runs of at least a specified length. The latter required a single pair anywhere in a window. The default answer wrongly required that pair to include the first element. That mistake passed the displayed tests. Five default and four Direct answers passed both examples but missed held-out cases. Both tie_break answers used a prohibited lambda. No answer in either comparison hit the token limit.

With Short, Direct lost **basins** by summing matching indices and **slow_lane** by counting separated entries as a run. The default answer on **tie_break** missed the empty case. Direct added a forbidden code fence there. Direct was slower in all six pairs. This small subset was fixed before inference. It overlaps the Off tasks, and its result is insufficient to generalize to full-function repairs. The Off gain clears the further-investigation criterion only. Neither mode meets the default-change criterion.

The historical pairs peaked at 48.63 °C with 2,161 MiB minimum available. The fresh comparisons peaked at 49.91 °C with 2,153 MiB minimum available. Each server took 19 seconds to start once. There were no per-reply reloads.

## Controls and replay

Greedy seed 1, presence penalty 1.5, no cached tokens. Off uses a 128-token cap. Short uses a 512-token reasoning budget inside 1,536 total tokens. The client checks for the separate reasoning signal and retains only final answers privately. Pair order alternates. Generation rates pool token counts over summed generation seconds. Costs include grading and every request in the stated arm. Manual review, transfer, startup and restoration are excluded. Reserve new projects for independent tests.

Replay the public evidence from the repository root with no model calls or generated code.

```sh
out=results/2026-12-13/lab-25
shasum -a 256 -c "$out/frozen.sha256"
shasum -a 256 -c "$out/controls.sha256"
python3 -B -m unittest discover -s quality/direct25
python3 -B -m quality.direct25.report | diff - "$out/summary.json"
```

For a new run, follow the [Jetson isolation rules](../../AGENTS.md#run-jetson-experiments-safely). Each job pauses ordinary chat. Use fresh private directories and idle, verified boost. On the Mac, `python3 -B -m quality.direct25.prepare` renders the fresh jobs. Supplying the reviewed private Round 23 root renders the two historical jobs after checking both hashes. Save the selected output privately as `requests.json`. Expected SHA-256 for the fresh file is `8521e6e56ba03aac34ee2c6ae02d2ace09b77b2c3337b0da8ef17e1a3c2efde1`, historical `cba60be67adf5f53d7c9a8093bbeb0af7639d3429949aca3283205f4e943e781`.

Copy the selected jobs, [client.py](client.py), [Round 24 run](../switch24/run) and a verified copy of its private server library into a new directory below the pinned runtime root. Match the local frozen checksums and the [Round 24 library hash](../switch24/README.md#control-checks-on-the-jetson) before dispatch. From the runtime root under Bash, set `d` to that relative directory name.

```bash
umask 077
sha256sum "$d"/{run,client.py,libllama-server-impl.so,requests.json} round12/isolate tune/monitor.py >"$d/manifest"
nohup bash "$d/run" "$d-out" >"$d/dispatch" 2>&1 </dev/null &
```

Check exit zero, dispatch, loaded libraries, slot counters, telemetry and restored boost health after each run. Keep raw logs on the board. Collect only `exit`, `load`, `rows.jsonl`, `guard.csv` and `answers.private` to a fresh private Mac directory. Review synthetic final answers and historical partners manually before grading. From the Mac root run `python3 -B -m quality.direct25.grade REVIEWED OUTPUT` with a fresh output filename. Supply `--previous REVIEWED_ROUND_23` for historical requests. Only the resulting measurements, checks and hashes are public.

For the [follow-up controls](CONTROL.md), repeat preflight in a new directory using the historical requests and same library. Include [control](control) and [solo.py](solo.py). The `plain` arm uses 1,024. Use 128 for `small` only if the first control still misses the cut-counting repair. Check restoration, hashes and idleness again between jobs.

```bash
umask 077
sha256sum "$d"/{control,solo.py,client.py,libllama-server-impl.so,requests.json} round12/isolate tune/monitor.py >"$d/manifest"
nohup bash "$d/control" "$d-out" 1024 >"$d/dispatch" 2>&1 </dev/null &
```

Name graded files `history.json`, `fresh.json`, `plain.json` and, when needed, `small.json` in the same fresh results directory. Pass the directory to `python3 -B -m quality.direct25.report`.
