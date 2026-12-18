# Round 132 · ISTA context on Orin NX

The goal is a usable 32,768-token slot. Preserve the original boost72 service, the ISTA IQ2_S shards, full-precision KV and index, the Q8 draft at depth four, the [Round 130 scheduler](../ista130/README.md), CUDA kernels, contract, sampling, batch 128 and specialist Short. Keep a 1,024-token reply budget including 512 thinking tokens. Test one change at a time.

## Decision rules

1. Start at the existing 2K control, then 4K and 8K. Check startup arithmetic, the first [Round 131](../../quality/ista131/README.md) repair by exact stripped hash and two cold prompts within 48 tokens of the input ceiling. Require three exact codes from the beginning, middle and end and a changed last code on the second prompt. Check thinking and normal completion. Count rendered inputs with the server. Budget another [25 MiB per additional 1,024 tokens](../round7/CAPACITY.md) and require at least 1,300 MiB projected before advancing.
2. If the unchanged configuration is too tight, map the expert projections of layers 33, 38 and 39 to the CPU at 8K. These [large tensors](../../ista/layers.csv) can be backed by reclaimable file pages in shared memory. Keep all other layers and the draft as before. Require the same repair hash to call it interchangeable.
3. If the answer changes, keep the unmodified fast route separate. Test the mapped configuration with unused prompt checkpoints disabled at 8K, 16K and 32K. Assess capacity independently of byte equality. Require both recall checks, a complete Short repair, four coding routes, four-row dispatch, scheduler reuse, the same memory gates and verified restoration. Only offer a changed profile separately after manual review and a passing [restricted repair grade](review.py) on the workstation, including the example, all 288 helper checks and 95 caller checks. Do not transfer the short-context 19/20 score to a different configuration.

Use the [device procedure](../../AGENTS.md#run-jetson-experiments-safely) and [rollback checks](../../ista/BASELINE.md). Work only with an idle, awake, verified owner. Keep the one-second 75 °C and 1,200 MiB guards. Abort on unexpected state. The workstation lease restores the original model and gateway in a finally block, including on rejection. Verify SSH, manifests, libraries, slot, lock, ports and gateway again. Gateway keys renew.

## Reproduction

Run `python3 -B -m unittest discover -s jetson/ista132` and the model selection, ISTA and portability suites. From the repository root use `python3 -B -m jetson.ista132.bundle "$scratch/NAME"` for each fresh location. Transfer the contents only to an owner-private directory of the same name below the runtime. The runner uses the installed release for the verified owner and a private copy of the workstation peer. No installation is required.

After the external idle checks, run one of these in each new directory with `umask 077`. Wait for a zero exit file and a restoration receipt, then repeat the external checks before starting the next. Inspect the guard samples and dispatch as each stage finishes.

```sh
nohup bash run base 2 4 8 >trial.log 2>&1 </dev/null &
nohup bash run mapped 8 >trial.log 2>&1 </dev/null &
nohup bash run mapped-cold 8 16 32 >trial.log 2>&1 </dev/null &
nohup bash run workstation >trial.log 2>&1 </dev/null &
```

The [probe](probe.py) uses a fresh server and authenticated local port for every size. It checks the live slot, parent process and pinned mappings. The first control sweep used the original quiet server and recorded the startup and answer checks. The second added dispatch and scheduler checks. The third saved just the synthetic repair separately for review. The current runner includes the extra checks throughout. `passed` records the strict original hash gate. `capacity` tests prompt handling separately. A true capacity result alone does not qualify a different coding answer.

Transfer only reviewed summary fields into evidence. Keep the private files outside Git on both hosts. On the workstation, inspect a complete repair with `python3 -B -m jetson.ista132.review "$private" "$sha256"` using its recorded hash. After review repeat with `--grade-reviewed` to run the restricted local checks. Never execute the raw answer. Use `python3 -B -m jetson.ista132.report` to validate the saved counts, hashes and limits. The [workstation check](workstation.py) runs the bundled SSH peer with synthetic frames, including an oversized follow-up and a resize under one lease.

## 18 December 2026 · Two workstation profiles

The unchanged setup fit through 8K. At its 1,479 MiB minimum, another 24K of cache would leave about 879 MiB, below the 1,200 MiB floor. No unmodified 32K run was attempted. The input embeddings were already mapped, the unused extra decoder block was already ignored and the prompt cache in RAM was already off. Deleting files would not release the required working memory.

[Capacity results and restricted grade](../../results/2026-12-18/lab-132/capacity.json). Each row covers a fresh load, arithmetic, one previously used coding repair and both cold retrieval prompts. The last column compares the repair to the original Short answer byte for byte after stripping surrounding whitespace.

| Configuration | Slot | Input per recall | Minimum available MiB | Peak °C | Same repair |
| --- | ---: | ---: | ---: | ---: | --- |
| Original | 2K | 989 | 1,642 | 46.38 | Yes |
| Original | 4K | 3,043 | 1,587 | 47.28 | Yes |
| Original | 8K | 7,151 | 1,479 | 48.00 | Yes |
| Map three layers | 8K | 7,151 | 2,281 | 47.72 | No, ungraded |
| Also disable checkpoints | 8K | 7,151 | 2,551 | 48.00 | No, solved |
| Same | 16K | 15,341 | 2,304 | 48.47 | No, solved |
| Same | 32K | 31,721 | 1,872 | 48.84 | No, solved |

All 14 extractions were correct with thinking on. The 32K slot held 640 MiB of keys and values and 160 MiB of index data. The draft sliding cache stayed at 11.25 MiB. The 32K answers took 179.10 and 181.65 seconds, of which 177.58 and 177.23 seconds went into reading the prompts. Repeating the prefix saved no time by design. Plan for minutes per turn near capacity.

The original 8K repair matched the old hash. Mapping layers 33, 38 and 39 moved 962 MiB of expert tensors to file-backed CPU mappings and changed the answer. At 8K, three prompt checkpoints held about 235 MiB near the end of the long input. They cannot benefit this cold-request transport. Removing them changed prompt batching and the answer again. All three checkpoint-free sizes returned the same new function, which passed the example and all 288 helper and 95 caller checks. This is one reused repair. The [20-task comparison](../../quality/ista131/README.md) and timing controls remain specific to 2K. The repeated filler tests measure retrieval of three values. Realistic cross-file reasoning, cached turns and sustained speed need separate tests.

### Workstation check

[Live receipts](../../results/2026-12-18/lab-132/workstation.json). The fast 8K menu profile caps checkpoints at one to preserve prompt splitting and bound the cost of multiple turns. It repeated the original repair hash, returned the three codes and rejected a follow-up that no longer fit. Switching to 32K preserved the earlier messages. Resending the follow-up recovered all three codes. The lowest samples were 1,573 MiB at 8K and 1,886 MiB at 32K in this check.

As a separate project request, the same repair included 800 lines of unrelated settings between the caller and the faulty helper. The rendered 10,795 tokens exceeded the 8K input guard. At 32K the returned function passed the example, 288 helper and 95 caller checks after manual review with the same restricted grader. The additional context changed the implementation again. This test repeats the same problem with extra text. It does not measure correctness on new projects.
