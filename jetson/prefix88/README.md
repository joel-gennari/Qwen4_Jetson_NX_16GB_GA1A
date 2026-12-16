# Round 88 · Checkpoints for typing on boost72

**Use the additional checkpoint for changing drafts on the qualified Jetson.** The late edit on a 630-token input took 518 ms instead of 2,212 ms. The first marked draft took 238 ms longer. This is a latency tradeoff for edits. Generation throughput was not tested here.

## Comparison

The [previous trial](../prefix87/README.md) replaced the last checkpoint and lost speed on exact repeats. This [patch](preview.py) keeps both existing breaks and adds one 24 tokens from the end. It leaves the maximum checkpoint count, model, template, routes, CUDA and decoding unchanged. A long shared prefix still needs a compatible recurrent state before the first changed token. No snapshots are written to disk.

The test was whether a second break could cut time across draft edits while preserving answer hashes, reuse on exact repeats, ordinary traffic, cancellation and the memory guard. A used r6. B used the same boost72 setup with the additional break enabled by a request hint. Both arms received identical requests, including hints. Each used a new isolated 32K server, one warm-up and the same [synthetic sequence](bench.py) on port 18094. Order was AB, BA, AB. Temperature was zero, seed 1, thinking off, maximum 32 tokens except for the interrupted poem. The independent baseline and initial draft at each length started with cache reuse disabled.

Times are medians of three complete loopback streams including the short answer, in milliseconds. The client pause, SSH and screen drawing are separate.

| Event | Cached tokens A → B | A | B |
| --- | ---: | ---: | ---: |
| Short edit | 13 → 13 | 558 | 563 |
| Medium first marked draft | 0 → 0 | 1,562 | 1,756 |
| Medium edit | 13 → 235 | 1,394 | 512 |
| Medium append | 13 → 235 | 1,405 | 533 |
| Medium repeat | 257 → 257 | 231 | 233 |
| Long ordinary request | 0 → 0 | 2,388 | 2,399 |
| Long first marked draft | 0 → 0 | 2,365 | 2,603 |
| Long edit | 13 → 606 | 2,212 | 518 |
| Long append | 13 → 606 | 2,199 | 537 |
| Long repeat | 628 → 628 | 234 | 236 |
| Long early rewrite | 13 → 13 | 2,216 | 2,433 |
| Replacement after cancellation | 13 → 427 | 1,766 | 515 |

Across the three runs per arm the 63 measured actions took 79.81 s vs 64.45 s (19.2% less). Board input was approximately 1,472 vs 1,148 J (22% less), estimated from voltage and current sampled about every 80 ms during requests. This includes idle draw during each request and excludes startup and pauses. Estimates for individual short requests are noisy. The one-second guard recorded 328 samples, at most 47.16 °C and at least 2,115 MiB available.

All 120 completed responses matched expected words, hashes and generation counts for their respective tasks with normal stops. Both coding and edit routes appeared in every run. All six interrupted streams released the slot, with median release times of 172 ms in both arms. This is a small edit-heavy workload. A first draft without further changes or a rewrite near the beginning can cost more. The short prompts and repeated edits are development cases now.

Run the [report](report.py) from the checkout root to validate the [measurements](../../results/2026-12-16/lab-88/rows.jsonl).

```sh
python3 -B -m jetson.prefix88.report results/2026-12-16/lab-88/rows.jsonl
```

## Scope and rollback

Only a changing fast preview gets a scheduling hint from the [gateway](../../ga1a_os/live.py). The client requires the same first 16 characters across consecutive input revisions. A single bracketed paste and ordinary submitted turns skip the hint. The router requires one completion, checkpointing enabled, at least 192 tokens from the last user boundary, at most 2,048 total and room for a split. The original prompt and exact submission ticket remain authoritative. The checkpoint never makes a draft answer valid for changed text.

The device keeps r6 and its complete boost72 manifest. The optional r88 library is independently pinned in the [launcher](../qwen4) and [runtime checks](../../ga1a_os/engine.py). The source patch is built from the pinned r6 source and existing Ninja commands using the [isolated builder](../prefix87/trial.py). A different build requires separate qualification. Private packages and engine migrations omit this binary. The ordinary r6 installation still supports live typing and exact arithmetic.

To revert the native change on the reference device, first confirm the gateway and slot are idle, stop the owner gateway and model under the trial lock, move the entire r88 directory outside the launcher search path and restart the same boost72 profile and gateway. Verify the mapped libraries, health and smoke checks. Reverting the package to 1.7 also requires restoring its original launcher. Preserve the launcher's hash with that release.
