# Round 117 · Five-position IQ4_XS projections

Hypothesis — Reuse the same decoded weight words across five positions, retaining the two native warp subtotals in one warp to avoid a shared reduction. Compare the pinned two-warp kernel on three [observed shapes](../../results/2026-12-17/lab-104/trace/dense.json). Vary occupancy, load width and shared staging. Maintain the two lane reductions and destination ownership by row parity.

Use the [Round 106 procedure](../ista106/README.md) on an idle device with an isolated synthetic CUDA graph. Keep the same device guard, launcher, rollback and postflight. Each graph walks four distinct matrices at one shape. Replay seeds 117017 and 117041, observed and two padded strides, sentinel regions, input integrity and zero rows. Require bit identity and finite results on every output. After warmup compare 24 event times per setting at each measured shape and seed with rotating order reversed on seed two. Select the first seed's fastest mode weighted by calls per pass (18, 6 and 12). Require that same mode to save at least 10% weighted on both seeds and regress no individual shape by over 2%. Otherwise stay with native. Any qualifying mode still needs separate full model verification. Keep the production profile unchanged.

## 17 December 2026 · Reject

[Device replay](../../results/2026-12-17/lab-117/probe/summary.json) matched 21,626,880 finite outputs, all guard cells and inputs. The fastest alternative on the first seed was mode 8 with eight warps, two resident blocks, shared activations and paired word loads. It took 10.683 vs 10.058 ms weighted on seed one and 10.681 vs 10.057 ms on seed two. Both were about 6.2% slower. Peak 45.593 °C and minimum available 12,623 MiB. Original service and lock checks passed after restoration. No change to inference. [Try sharing activations across rows](../ista118/README.md).

For a fresh replay run `python3 -B -m unittest discover -s dot-experiment/ista117`, generate with `python3 -B dot-experiment/ista117/bundle.py "$scratch/NAME"` and follow the [device procedure](../ista106/README.md#offline-checks-and-replay) using the new name and the Round 117 report script.
