# Round 116 · Integrate the Q8_0 dense projection

**Hypothesis** — One warp can cover all 256 inputs, removing a redundant second warp and its reduction. First require the [Round 106](../../dot-experiment/ista106/README.md) replay to pass on two seeds with the same selected mode. Change only the observed Q8_0 five-position shape at 256 → 8,192. Keep the other shapes, fusion, routing, expert kernels and graph settings intact.

Use the [Round 107](../ista107/README.md) library as control. Apply the same production parity and [paired qualification](../../ista/README.md#qualification) to the private candidate. Require positive pooled generation and wall gains, two of three pair wins, unchanged output hashes, proposal counts, cold requests, no new cutoffs, exact edits, at most 5% edit slowdown and clean dispatch on both arms. Use the same 2K, depth four, 128 batch and r6 greedy coding workload. Stop on thermal or memory guard violations. Leave the control intact, restore the original owner model, release the lock and restore the attached owner gateway. Verify SSH, mappings, checksums, ports, lock and smoke after each stage.

## 17 December 2026 · Retain in isolation

[Paired results](../../results/2026-12-17/lab-116/ista116/pairs/summary.json) · [Qualified build](../../results/2026-12-17/lab-116/ista116/pairs/qualification.txt)

Mode 9 won 40.53 → 43.41, 39.90 → 42.68 and 40.09 → 42.91 generation tokens/s. Pooled generation improved 40.20 → 43.03 (+7.04%), and request throughput 38.48 → 41.09 (+6.78%). Six long requests took 147.72 → 138.34 s including overhead. Mean generation time per pass fell 93.66 → 87.50 ms, with median first text 1.003 → 0.980 s. All 5,685 tokens, 4,169 of 6,040 accepted drafts, cold routes and answer hashes matched. All three exact edits passed, taking 15.72 → 15.38 s. No cutoffs. Startup took 25–27 s per load, excluded from requests. Model guard minimum 1,495 MiB, peak 48.843 °C. Original owner, mapped libraries and gateway checks passed after recovery.

Use `python3 -B -m unittest discover -s jetson/ista116`, then `python3 -B -m jetson.ista116.bundle "$scratch/NAME"` with the [paired procedure](../ista101/README.md). Score with `python3 -B -m jetson.ista116.report results/2026-12-17/lab-116/ista116/pairs`. Repeating the run requires a new name and fresh evidence.
