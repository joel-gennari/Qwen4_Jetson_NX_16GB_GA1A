# How often does one verification block reuse an expert?

A five-position block selects eight experts per position. If multiple positions use one expert **in the same layer**, a future kernel could load and decode those weights once while computing separate dot products for each activation. The [five-position trace](../../results/2026-12-12/lab-12/five12/operators.tsv) attributed 19.00% of summed kernel time to the specialized fused path and 14.61% to specialized down projections. Earlier probes timed distinct experts. This diagnostic measures how often routes overlap. It does not establish speed gains, actual cache misses or repeated expert costs.

## Protocol

Use the [qualified five12 backend](../../results/2026-12-12/lab-12/five12/backend.sha256) as control. Require all six long coding replies, prompt lengths, generated lengths, proposals and acceptances to reproduce the [depth-four control records](../../results/2026-12-12/lab-12/depth4/) in [reference.json](reference.json). Compare stock, tiles and sphere separately from calendar, runsort and quota. Keep Q8 DFlash2 at four proposals, one 32K slot, batch 1,024, greedy seed 1, Off, cache disabled, MAXN and 512-node graph chunks. Do not execute any answer. The control includes the known quota failure.

[The private build](build.py) inserts a separate read-only device observer in the existing MMVQ path before the format switch for the 512 → 2,048 down projection with 256 experts, eight routes and five positions. One thread reads the device's strided routes in the original stream. It rejects invalid slots and duplicates within a position, and counts distinct experts across all five. It leaves dispatch, weights and activations alone. [The inventory](../../portability/baseline.json) predicts eight IQ2_XXS, 24 IQ2_XS and eight IQ2_S down observations per round. Require those counts for every request. All rounds must have four proposals, as checked by the reference totals and one anchor per verification round. A missing path, truncated log or changed result invalidates the pass.

[The smoke check](smoke.cu) captures the observer once and replays it with four different layouts at the same address. Require 40, 8, 24 and invalid in order. In each model request, captured device observations must outnumber host captures. A host dispatch counter alone cannot count CUDA graph replay. The temporary server log lives in a private directory on shared memory and is removed after the pass. Only aggregate histograms and count checks leave the process for collection. No prompts, text, token IDs or expert IDs belong in the results. The device print statements perturb scheduling, so discard timings.

**Stop** if either trio averages more than 28 distinct experts out of 40 assignments. Pool by layer observation within each trio. Passing means at least 30% repeat assignments in both groups. That threshold is an engineering screen. A pass only justifies a separate synthetic kernel test using representative repeat patterns. Require finite bitwise parity, at least 5% lower weighted kernel time including grouping costs and no regression on fully distinct inputs before considering a model trial. Keep all original routes and reduction order.

## Run and restore

Run `python3 -B -m unittest discover -s dot-experiment/reuse13` and `bash -n dot-experiment/reuse13/run` locally. Follow [Jetson preflight](../../AGENTS.md#run-jetson-experiments-safely) and [isolation](../../ROUND7.md). On the runtime side use fresh directories under the runtime root.

- Copy build.py, observe.cuh and smoke.cu to `dot-experiment/reuse13/`.
- Copy run, client.py and reference.json to `reuse13/`, alongside the current [compare.py](../../jetson/round11/compare.py), [pairs.py](../../jetson/round12/pairs.py) and [isolate](../../jetson/round12/isolate).
- From the runtime root with idle boost serving, use a fresh output name and separate redirected log.

```sh
umask 077
nohup bash reuse13/run fresh-reuse13 >fresh-reuse13.log 2>&1 </dev/null &
```

The [runner](run) guards the build, graph smoke and one six-request pass separately. It checks the selected library and uses isolated loopback port 18094. The isolation trap restores chat. Confirm unchanged profile, SSH, chat health, exit codes and guard traces before reviewing counts. Collect only counts.jsonl, smoke.txt, backend.sha256, exit codes and guard CSVs. Keep source copies, logs and binaries private. Discard the isolated backend to retire the observer.

## Outcome · 12 December 2026

[All six responses](../../results/2026-12-12/lab-13/reuse/counts.jsonl) matched the depth-four control. The [graph replay check](../../results/2026-12-12/lab-13/reuse/smoke.txt) passed. Within each layer there were 23.9153 distinct experts per 40 selections across 31,080 original observations, and 23.9845 across 32,800 newer observations. That means 40.21% and 40.04% of assignments were repeats. Both clear the threshold for a separate grouping probe. Real caches may already avoid some reads, and detecting duplicates and coordinating work have costs. No speed conclusion.
