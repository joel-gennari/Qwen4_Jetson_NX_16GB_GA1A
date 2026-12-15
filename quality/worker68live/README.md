# Round 68 · Headless worker checks

[Worker guide](../../ga1a_worker/README.md) · [Process controls](../worker68/check.py) · [Live plan](PLAN.md) · [Timing design](PAIRS.md) · [Observed rates](../../results/2026-12-15/lab-68/summary.json)

## From an editor-independent queue to verified files

The [process test](../../results/2026-12-15/lab-68/scripted.json) submitted a job through a separate CLI process. No request went to the occupied slot. A second worker could not take the lease. Restarting with an outstanding decision preserved the exact approval digest. The two edits required two calls. A paused generation resumed and a cancelled one made zero writes. The [recovery test](../recovery67/README.md) independently exercised process termination after file exchange.

On a [40-file chain](../../results/2026-12-15/lab-68/scale.json), three successive worker processes reported 1, 2 and 40 completed steps. Each of 40 requests carried the original goal, retained rule and only the selected inputs. The scripted provider saw the previous result and current file, never the withheld file or the current answer key. All 40 files matched after the restart sequence. The fixture declared 1,536 input tokens per call, 61,440 in total. This tests the orchestration across separate requests. It is neither one long context nor a measurement of the model's ability to finish a 40-step project.

The [live adapter](../../results/2026-12-15/lab-68/probe.json) qualified on the unchanged single-slot boost server with a 32,768-token context. The [live project](../../results/2026-12-15/lab-68/project.json) ran the CLI and worker on the 16 GB Jetson. It migrated a JSON configuration, updated a dependent export and changed a Python display function. One worker stopped after the first step. Another opened the same queue and completed the remaining two. Three calls, three edits, no retries. A separate comparison confirmed all three files and the unchanged caller. The Python text was checked without execution. The three edits generated 247 tokens in 8.30 generation seconds (29.77 tokens/s) and took 13.03 seconds including CLI, model and verification work.

## Longer replacements

The [paired measurements](../../results/2026-12-15/lab-68/pairs.json) used three precisely specified, largely copy-preserving edits. Each pair reused the task with fresh worker processes and workspaces. The same server remained active. The order alternated by pair. One token of rendered prompt length differed between modes. No generation failures or retries. The result had to match the expected file hash and an external byte comparison.

| Generated tokens per second | Thinking up to 256 | Thinking off |
| --- | ---: | ---: |
| Python default | 56.06 | 57.80 |
| JSON zones | 33.81 | 35.25 |
| Markdown table | 31.25 | 31.67 |
| Total generated tokens / total generation seconds | 36.99 | 38.11 |
| Generated tokens / total wall seconds | 29.12 | 29.16 |
| Seconds for three jobs | 37.46 | 35.84 |
| Verified files | 3/3 | 3/3 |

**Use thinking off selectively for straightforward, fully specified replacements.** It saved 1.62 seconds across this trio with no losses. This small screen does not establish a general advantage. Only the Python pair cleared 50 tokens/s. The six generations together reached 37.53 tokens/s. The standard worker still allows 512 thinking tokens. Count model-reported generated tokens, which may include thinking, separately from verified changes. The previous [49.71 tokens/s](../../jetson/round16/README.md#final-matched-repeat) benchmark used a different workload.

All three guarded bundles exited successfully, including the initial probe. Maximum temperature was 46.218 °C and minimum available RAM was 1,876 MiB. The same server PID, profile, loaded libraries, SSH connection and idle slot were checked. All three scratch bundles were removed. No system service was installed. There is no claim of unattended operation under power loss, guaranteed throughput or correctness on arbitrary projects.

## Reproduce

Run the following from the source root. The tests use temporary projects. The first five commands require no Jetson.

```sh
d=results/2026-12-15/lab-68
python3 -B -m unittest discover -s ga1a_worker
python3 -B -m quality.worker68.check | diff - "$d/scripted.json"
python3 -B -m quality.worker68live.local
python3 -B -m quality.worker68live.scale | diff - "$d/scale.json"
python3 -B -m quality.worker68live.report | diff - "$d/summary.json"
shasum -a 256 -c "$d"/*.sha256
```

For a fresh development replay, follow the [Jetson procedure](../../AGENTS.md#run-jetson-experiments-safely). Build the probe and project separately with `python3 -B -m quality.worker68live.bundle NEW_DIRECTORY probe` and the same command using project. Build the pair trial with `python3 -B -m quality.worker68live.paired_bundle NEW_DIRECTORY`. Use a fresh private directory on each host per trial. Transfer the bundle including its subdirectories. Launch the staged [guarded run script](../decomp45/run) from the runtime root with `nohup bash DIRECTORY/run >DIRECTORY/dispatch.log 2>&1 </dev/null &`. Require an idle verified service before each trial. Check the exit file, loaded libraries, dispatch log, guard, measurements and restored health before moving on. Keep only sanitised counts and measurements in version control. These examples are used.
