# Round 87 · Can a later edit reuse more of the prompt?

**Keep boost72 in normal service.** On a 687-token request the isolated candidate reused 663 tokens instead of 13 and cut median time to a complete revised answer from 2.329 s to 0.415 s. It also slowed the initial request and a repeat. The candidate remains experimental.

## Why the prefix disappears

When the owner changes the last word, the rendered prompt already contains several tokens after that word. The r6 router saves a checkpoint four tokens from the end. That state includes the word being replaced. The server finds the common token prefix, but for this recurrent model it also needs a compatible state at or before the point of divergence. On these examples it returned to a checkpoint 13 tokens into the prompt, near the beginning of the user turn. A larger cache limit on its own would not move that checkpoint.

The isolated [patch](trial.py) moves the final split from 4 to 24 tokens before the end for inputs of 128–2,048 tokens. It preserves the earlier split, slot size, checkpoint count limit, quantization, template, draft settings and sampling. The boundary is a heuristic. An earlier edit can still invalidate it. A later split leaves fewer tokens to process on an unchanged repeat. No slot snapshot files, new system settings or production libraries were installed by this trial.

## Results

Each column gives the median of three measurements on one Jetson Orin NX 16 GB. Times include prompt processing and the entire short answer over loopback. Interactive network and display time are separate. A is boost72. B uses only the modified router. The order was AB, BA, AB.

| Request | Input tokens | Reused A → B | A ms | B ms |
| --- | ---: | ---: | ---: | ---: |
| Short edit | 46 | 13 → 13 | 582.1 | 567.2 |
| Medium fresh | 176 | 0 → 0 | 1,251.9 | 1,371.7 |
| Medium edit | 176 | 13 → 152 | 1,087.9 | 397.7 |
| Medium append | 180 | 13 → 152 | 1,123.0 | 516.5 |
| Medium repeat | 180 | 176 → 156 | 239.3 | 398.2 |
| Long fresh | 687 | 0 → 0 | 2,529.1 | 2,677.8 |
| Long edit | 687 | 13 → 663 | 2,328.8 | 415.4 |
| Long append | 691 | 13 → 663 | 2,375.9 | 523.3 |
| Long repeat | 691 | 687 → 667 | 234.7 | 403.0 |

All 90 scored outputs matched their expected answers, hashes, prompt lengths, generated token counts and stop conditions across runs. Each process also received an unscored warm-up. The same coding route served all cases. There were 261 guard samples including compilation, at most 46.625 °C and at least 2,074 MiB available. This small test checks final-word edits, appended instructions, identical repeats and sums of eight to ten ones. It cannot establish general coding quality or sustained generation speed.

The standalone model correctly counted the ones. On A the ninth and tenth terms still took 571.1 and 584.0 ms. These inputs are below the patch threshold and only 13 prompt tokens were reused. The [fast terminal](../../ga1a_os/LIVE.md) now uses an independent exact subtotal for plain integer sums. Appending a number needs no inference call for the sum.

## Recheck the evidence

Run from the repository root.

```sh
python3 -B -m unittest discover -s jetson/prefix87
python3 -B -m jetson.prefix87.report results/2026-12-16/lab-87/rows.jsonl
```

[Scored requests](../../results/2026-12-16/lab-87/rows.jsonl) contain synthetic answer digests and counters only. The candidate library SHA-256 was `876514b59128eba2794e0204c77cf7344ac66774ae50df27f95719b43017a0ac`. The [trial worker](trial.py) assumes a private build tree and a separate, supervised launcher. It does not manage normal chat or recovery. For a new comparison follow the [device procedure](../../AGENTS.md#run-jetson-experiments-safely), including a fresh private directory, exclusive lock, verified idle gateway and model, one-second monitor and guaranteed service restoration. Trial port 18094 only. Never place experimental libraries under an existing digest.

Next test a preview-specific checkpoint while preserving the final four-token checkpoint for ordinary submissions. Measure the added time and memory per preview, interruptions and exact repeats before considering deployment.
