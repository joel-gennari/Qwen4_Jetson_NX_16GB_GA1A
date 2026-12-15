# Boost72 · Faster coding on the 16 GB Jetson

[Decision rule](PLAN.md) · [Activation sharing](../../dot-experiment/down71/README.md) · [Eight row pairs](../../dot-experiment/down72/README.md)

This comparison reuses the six long coding prompts behind the 49.71 tokens/s result. It keeps two short cutoffs and all other earlier limitations in the reference. Three extra prompts exercise new signatures and output delivery. They are scored separately. No timing answer is executed.

## Decision · 16 December 2026

**Use boost72 on the upgraded reference device.** The new GPU implementation was faster on all six long coding tasks. The same 5,647 tokens took 107.51 generation seconds compared with 113.71 seconds on boost. The previous 49.71 tokens/s result came from a separate run. This comparison uses the paired control from the same trial.

| Workload | Boost tokens/s | Boost72 tokens/s | Boost72 including request overhead |
| --- | ---: | ---: | ---: |
| Original three long tasks | 51.32 | 54.25 | 50.92 |
| Newer three long tasks | 47.78 | 50.57 | 47.66 |
| **Six long tasks combined** | **49.66** | **52.53** | **49.40** |
| Six short tasks | 48.15 | 50.91 | 45.03 |
| Three edits | 57.60 | 59.36 | 40.93 |
| Three fresh functions | 49.66 | 52.57 | 47.46 |

[Paired results](../../results/2026-12-16/lab-72/comparison/summary.json) · [Library verification](../../results/2026-12-16/lab-72/comparison/libraries.txt) · [Dispatch checks](../../results/2026-12-16/lab-72/comparison/dispatch.json)

Compiled for SM87 with the same IQ1_M weights, Q8 DFlash2 depth four, 32K slot, 1,024 physical batch, 512-node graph chunks, greedy sampling and thinking off. Only the IQ2 down projection changed. Each GPU block reuses the same activation data across more output rows. Each candidate process used the selected branches for all three formats. Three matched pairs alternated AB, BA, AB. The combined rate uses total tokens divided by total generation time. Including request overhead, the six long tasks improved from 46.84 to 49.40 tokens/s. Startup time is separate. Peak temperature on the candidate was 47.968 °C and minimum available RAM was 2,035 MiB.

All 32 answers had identical hashes, prompt and output lengths, finish reasons and draft counts. The short groups and bisect answers still reached their caps. The three new functions parsed and matched by name. We did not execute them. Each task was run once per build. Different tasks, longer contexts and thinking budgets can produce different rates.

The [live verification](../../results/2026-12-16/lab-72/live/live.jsonl) checked the selected profile, loaded libraries, both routing paths and four answer hashes. In a [headless replay](../../results/2026-12-16/lab-72/worker/rows.jsonl) both jobs survived a worker restart and passed 20/20 application cases without retries. Their 12 requests used up to 256 thinking tokens each. Together they produced 1,365 tokens at 37.40 tokens/s and took 52.41 seconds overall. This is a check on previously measured projects.

## Select or roll back

The launcher remembers the selection. On the qualified board, `~/qwen4/qwen4 status` should show `boost72`. For a headless rollback, wait for an idle slot, stop the server with `~/qwen4/qwen4 stop` and run `~/qwen4/qwen4 start boost`. To return, use the same stop procedure and `~/qwen4/qwen4 start boost72`. The optional Mac switches are `--boost` and `--boost72`. The original boost library, template and manifest are unchanged. Earlier lab scripts that require boost must use the original profile.

## Repeat locally

Use a clean checkout on the Mac. The tests use scripted inputs and disposable files.

```sh
for dir in dot-experiment/down71 dot-experiment/down72 jetson/speed71
do
    python3 -B -m unittest discover -s "$dir" || exit 1
done
python3 -B dot-experiment/down71/score.py results/2026-12-16/lab-71/probe/probe.txt
python3 -B dot-experiment/down72/score.py results/2026-12-16/lab-72/probe/probe.txt
d=results/2026-12-16/lab-72/comparison
python3 -B -m jetson.speed71.report "$d" | diff - "$d/summary.json"
```

## Reproduce on the reference device

Use the [device procedure](../../AGENTS.md#run-jetson-experiments-safely) on the pinned 32K IQ1_M installation with idle boost and the original qualified objects. The isolation scripts take the experiment lock, stop idle chat, and restore it with the lock descriptor closed. Never start a second workload. Use new private directories for each trial. Keep the GPU sources in separate work areas from published checkouts.

1. Run [Round 71](../../dot-experiment/down71/PLAN.md) and then [Round 72](../../dot-experiment/down72/PLAN.md) individually with the guarded probes. Verify both sets of output, exits, telemetry, hashes, SSH and chat availability. Keep down71 in place for down72. Supply both link scripts and the corresponding manifests.
2. From the source root run `python3 -B -m jetson.speed71.bundle NEW_DIRECTORY`. Transfer the directory under the runtime root on the device. It contains the prompts, separate scoring references, the comparison scripts and hashes for both the bundle and runtime dependencies.
3. From the runtime root launch the staged [build](build) with `nohup bash DIR/build DIR/compile down72 >DIR/compile.log 2>&1 </dev/null &`. Keep the output directory new. Verify both exit files, the memory and temperature trace, build log, candidate library and its qualification manifest. Verify boost has returned to service before continuing. If a source, object or signature differs, requalify it before proceeding.
4. Launch the staged [comparison](run) with `nohup bash DIR/run DIR/comparison down72/full DIGEST >DIR/comparison.log 2>&1 </dev/null &`. Use the reviewed candidate SHA-256. Each arm loads its own isolated server at 18094, checks the library mappings and 32K context, runs the fixed requests without cache reuse and exits. The monitor guards the process group. Require a zero overall exit and six completed arms. Verify profile, original hashes and serving state again.
5. Run [dispatch.py](dispatch.py) on the comparison directory on the device. Inspect the arm digests and compare markers. Collect only the six numbered JSONL, CSV and exit files, dispatch counts and digests. Leave server logs and generated replies out of source control. The [report](report.py) consumes only the recorded counters, hashes and status fields.

A failed compile can be repeated in a fresh output directory after reviewing its cause. The first linker invocation here checked the digest of a binary object and then tried to decode that object as UTF-8. It stopped before compiling. The corrected check verifies the binary digest directly. The selected kernels, input data and thresholds were unchanged.

## Activated build

The [compiled library receipt](../../results/2026-12-16/lab-72/build/compile2/link.txt) and [profile manifest](../boost72.sha256) pin the tested build. Other toolchains or paths can change the binary. Requalify any different build before using it. Do not edit the hash to make it pass.

On the reference installation we ran `python3 -B -m jetson.speed71.release NEW_DIRECTORY` to verify the recorded comparison and assemble the [activation bundle](release.py). The one-time [activation](activate) requires the previous launcher digest and an idle original boost installation. Run only on a matching, previously unupgraded device after the complete comparison. Use the same detached procedure with `nohup bash DIR/activate DIR/live >DIR/live.log 2>&1 </dev/null &`. Inspect the exit, telemetry, profile, SSH and four live answer checks. Preserve the old launcher for rollback. An installation with boost72 already selected needs no activation step.

For a headless replay on idle boost72, use `python3 -B -m jetson.speed71.worker NEW_DIRECTORY` and follow the [Round 69 procedure](../../quality/projects69/PLAN.md). It selects the new profile and manifest for the same guarded job.
