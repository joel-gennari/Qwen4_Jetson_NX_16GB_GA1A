# Does repeating 16 internal layers improve first-pass coding?

**13 December 2026 · Keep the normal one-pass model.** With thinking Off, both looped configurations lost a previously solved task and took longer on this Jetson. [Aggregate results](../../results/2026-12-13/lab-20/summary.json) · [Per-function checks](../../results/2026-12-13/lab-20/grades.jsonl)

| Passes | Complete functions | Checks passed | Model + grading | Decode tokens/s | Solves per measured hour | Minimum available RAM |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 8/12 | 68/88 | 128.13 s | 16.41 | 225 | 4,153 MiB |
| 2 | 7/12 | 68/88 | 169.60 s | 11.85 | 149 | 3,984 MiB |
| 3 | 7/12 | 66/88 | 220.91 s | 9.13 | 114 | 3,831 MiB |

Both looped runs missed the even-length palindrome. Two passes also lost the shelf optimization. The only gain, at two passes, came from avoiding a `raise` statement in the circular elimination problem. The one- and three-pass answers used it for invalid steps outside the specified domain. The worker rejects the entire function even when the branch is unreachable. This gain does not establish better reasoning. Excluding the affected task from all arms as a secondary check gives **8, 6 and 7 of 11**. No truncations or formatting failures. Passing the bank cannot establish general correctness.

The result rules out promoting this configuration on this screen. It leaves open whether repeating layers could save reasoning tokens on failed functions when thinking is enabled. Use new cases and account for the loss of drafting and any model reloads before considering that tradeoff.

See [which layers and experts repeat](placement.md) and the [follow-up with thinking enabled](../budget21/README.md).

## What changed inside Qwen4

The [v2.2 adapter](https://huggingface.co/sliderforthewin/Looped-Qwen4-35B-A3B) adds learned connections between passes over layers 12 through 27 of the 40-layer model. The weights in those layers are shared. Each pass gets separate attention and recurrent state. With two passes the model traverses 56 blocks per token. With three it traverses 72. Only the final result reaches the output head. It generates one answer, with no feedback from tests. No local training or edits to the base weights are involved. The [smaller 16–23 adapter](https://huggingface.co/halofx/Qwen4-35B-A3B-Looping-Adapter) uses a different bridge and exit gate. It was outside this comparison.

[Our analysis of published grades](paired.md) found uncertain accuracy gains. The strongest lead was shorter thinking on HumanEvalFix. Here we test a separate question, whether recurrent depth helps direct coding when thinking is Off. The [earlier full-function experiment](../round19/README.md) let Qwen write loops in Python. The [targeted retry](../round19/README.md#independent-short-result) used another request after a failing check. Neither repeated transformer layers.

## Protocol fixed before grading

The hypothesis was that extra internal passes would solve more of [12 fresh functions](cases.py) while retaining each one-pass solve. Test both depths and report losses even if totals improve. Count a solve only for a complete function with the expected name and parameters that passes every case. Each prompt includes two examples. Another 64 checks stay off the board. Freeze SHA-256 `bf3889cf54b847e6308ea56bd849f856f37d22b86be6b684d9995a3f6d5a1a08`. Use independent reference implementations in [test_cases.py](test_cases.py).

- **Control** uses the same isolated patched library, adapter shard loaded but inactive, one pass. All arms run IQ1_M, IQ4_NL PLE, MAXN, one 4,096-token slot, batch 512, physical batch 128, r6, compact sampling, group15 CUDA, the boost template, no speculative drafting, LoopCD off. The comparison isolates the adapter and repeated layers within this library. Production boost uses 32K and DFlash2. Its throughput is a separate measure.
- **Schedule** splits the bank into three blocks of four. Run depths 1/2/3, 2/3/1, 3/1/2 in sequence, restarting the isolated server for each depth. Use [identical prompts](trial.py), seed 1, temperature zero, presence penalty 1.5, zero cached tokens, no thinking, 384 output tokens and a 90-second request limit. The router logs coding for all arms because speculative matching is disabled.
- **Scoring** uses the [Round 19 parser](../round19/evaluate.py) and [restricted worker](../grade.py) after manual review. Cutoffs, malformed answers, unsupported Python and wrong behavior are separate outcomes. The inherited prompt lists fewer methods than the worker accepts. The metric is executable correctness under the worker, without a separate method-list penalty. Count model request and grading time, including failures. Exclude server starts, shutdowns, transfers and human review. Divide total generated tokens by summed generation seconds.
- **Rollback** uses the existing [isolation script](../../jetson/round12/isolate) to restore the previous boost profile and service. Use the [guard](../../jetson/tune/monitor.py) at one-second intervals, 75 °C maximum and 1,200 MiB minimum available. No default change based on this small screen.

## Reproduce

Use a private runtime matching the [pinned installation](../../AGENTS.md#run-jetson-experiments-safely), with the original Ninja build outputs, healthy idle boost, and no other jobs. Check hashes, users, memory, disk and temperatures first. Keep the adapter and raw output outside Git.

1. In a fresh runtime directory such as `lab-20-build`, put [build.py](build.py), [run](run), [trial.py](trial.py), [the loop5 source patch](https://raw.githubusercontent.com/internet-projects/looped-qwen4/llama-4066b9d-loop5/llama.cpp/qwen4exp-loop.patch) as `loop.patch` and [the loop5 release's looped-qwen4-loop.gguf](https://github.com/internet-projects/looped-qwen4/releases/tag/llama-4066b9d-loop5) as `adapter.gguf`. Check both SHA-256 values against build.py. Review the patch before building. The builder patches a source copy, keeps the existing CLI, adapts the scheduler callback and relinks a separate libllama.
2. In the source checkout, run `python3 -B -m quality.loop20.trial` and transfer its stdout as `requests.json` to that directory. Only public prompts go to the Jetson. SHA-256 `b74556a32cabdd4d5b853b3e84ec78df05c066e3fcdba85a96a4a3c8b8387e24`.
3. From the Jetson runtime root, with Ninja on PATH, use the commands below in **two stages**. Wait for a successful guarded build and check its digest, log and telemetry before starting the isolated comparison. Use fresh directories on repeats.

```bash
umask 077
d=lab-20-build
nohup python3 -B tune/monitor.py "$d/build.csv" nice -n 16 python3 -B "$d/build.py" "$d" >"$d/build.log" 2>&1 </dev/null &
wait "$!"

# After the build checks and a new idle check
sha256sum "$d"/{libllama.so.1,adapter.gguf,requests.json,trial.py,run} round12/isolate >"$d/pinned.sha256"
nohup bash "$d/run" lab-20-test >lab-20-test.log 2>&1 </dev/null &
```

Inspect dispatch, loaded library checks, pass counts, routes, individual exits, memory and temperature. Verify the previous server, SSH and profile. Copy only the nine numbered .private, .jsonl, .csv and .exit files plus exit into a fresh private folder on the grading Mac. Review every answer as text. Then use `python3 -B -m quality.loop20.report GRADES --reviewed PRIVATE_DIRECTORY` with a new GRADES file. Preserve only anonymous grades and aggregates. To replay the totals without model answers, run the following command from the repository root.

```sh
python3 -B -m quality.loop20.report results/2026-12-13/lab-20/grades.jsonl
```
