# Round 144 · Resident ISTA 64K and the 32K fallback

The reference workstation uses **ISTA 64K Quick**. Use `/model ista32` to load the former FP16 configuration for a session. Use `/model ista64` or exit to restore the resident model. See [input budgets](../../ga1a_os/PROJECT.md#ista-thinking-modes) and [upgrade and recovery](../../ga1a_os/ISTA_RESIDENT.md#upgrade-a-resident-installation). The model weights are unchanged.

## Matched comparison

We compared the complete profiles used on the reference Orin NX 16 GB in MAXN. The 32K control uses FP16 keys, values and index keys at batch 512. The 64K candidate uses Q8_0 for all three at batch 256. Both use IQ2_S with the BF16 table, three mapped expert layers, Q8 draft at depth four, CUDA 129, engine 130, router 134 and two long checkpoints. This comparison changes three settings together. It cannot isolate a cache precision effect.

Every task got one cold first attempt per profile with identical rendered inputs, greedy decoding, seed one and zero presence penalty. The [frozen bank](freeze.json) interleaves the [20 regression repairs](../../quality/ista131/README.md) across three blocks, each ending with a new project. Each block starts a new monitored process per profile. Order was 32/64, 64/32, 32/64. No retry, correction, execution feedback or answer selection. A short answer has 512 thinking tokens within 1,024 total. A project has 4,096 within 5,120. We kept the 75 °C and 1,200 MiB stop and 1,300 MiB acceptance floor.

The [three new rules](bank.py) use the existing eight-file synthetic package template. Each prompt supplies both editable modules and four supporting files. The alarm project combines duplicate readings at each minute and counts consecutive qualifying readings. The reagent project sorts usable shelf lives and forbids pooling kit remainders. The ballot project sums votes per club and includes every tie at the highest distinct levels. Each project counts once. Review both literal edits, apply to a disposable fixture and use restricted checks for the two functions and service caller. A failed delivery, changed scope, missed check or cutoff receives no credit. The matched prompts all fit 32K. This is a small regression and transfer test.

## Results on 20 December 2026

[Timings, allocation checks and restricted grades](../../results/2026-12-20/lab-144/comparison.json). Request time includes input counting, prompt processing and the visible and reasoning tokens. Model loads, profile changes and offline grading are excluded. Generation throughput divides summed generated tokens by summed generation seconds.

| First attempts | 32K FP16 | 64K Q8 |
| --- | ---: | ---: |
| Short repairs solved | 19/20 | 18/20 |
| Short requests, total | 382.35 s | 395.66 s |
| Short generation | 35.76 tokens/s | 34.75 tokens/s |
| New two-file repairs solved | 3/3 | 3/3 |
| Two-file requests, total | 113.13 s | 137.81 s |
| Two-file generation | 33.89 tokens/s | 29.45 tokens/s |
| All requests, total | 495.48 s | 533.48 s |
| Prompt processing alone, total | 97.35 s | 110.64 s |
| Target and index cache | 800 MiB | 850 MiB |
| Minimum available RAM by block | 1,527 / 1,520 / 1,515 MiB | 1,551 / 1,639 / 1,570 MiB |
| Peak temperature | 45.25 °C | 44.84 °C |

Both profiles missed `highlight`. Only 64K missed `standings`, incrementing the initial rank before assigning the first player. There were no new solves or cutoffs. The larger profile took 7.7% longer overall and 21.8% longer on the three paired repairs. Its lowest sampled available RAM was 36 MiB higher, a small difference relative to variation across blocks. The smaller batch limits working memory. Keep 64K for capacity and use 32K when the request fits and speed or short-repair accuracy matters. A single attempt on each project cannot establish a general accuracy difference.

| New project | Input tokens | Checks per profile | 32K elapsed | 64K elapsed |
| --- | ---: | ---: | ---: | ---: |
| Alarms | 3,605 | 2,989 | 36.84 s | 45.75 s |
| Reagents | 3,633 | 2,989 | 40.51 s | 40.41 s |
| Ballots | 3,600 | 2,971 | 35.78 s | 51.65 s |

## Larger input and installed service

A separate [shuttle repair](long_pair.py) tested the installed 64K owner through the workstation peer. The six selected files are within the usual sharing limits. We supplied 1,400 artificial prior exchanges in the test frame to reach **45,651 rendered tokens**. Normal project history remains bounded. The peer retained the chat code across 64K → 32K → 64K. With Deep thinking the 32K profile refused this input before generation. The same prompt on 64K returned two applicable edits in **259.59 seconds**. They passed [499 ingest, 1,364 policy and 1,129 caller checks](../../results/2026-12-20/lab-144/long.json). The owner monitor recorded at least 1,676 MiB available and at most 45.062 °C across the first 302 samples after returning to 64K. This extra case measures capacity and is excluded from the matched scores.

The updated workstation 1.3.0 opened in ISTA 64K Quick with 64,512 input tokens available before template overhead. The authenticated text API returned the requested arithmetic result. With Deep, the live counting route accepted 60,411 tokens and reported 60,418 as two over budget. The first terminal driver timed out waiting for exit. Draining the pseudo-terminal and sending Return confirmed clean exit. The resident service remained enabled with the original signed 1.13.0 installation intact. No reboot was performed.

For an approved replay on the upgraded, idle board run `python3 -B -m jetson.ista144.long_pair live "$scratch/long"` with a fresh directory. This temporarily switches to the 32K fallback and rotates the gateway key. Inspect the synthetic answer privately. Use `python3 -B -m jetson.ista144.long_pair grade-reviewed "$scratch/long" DIGEST` only after reviewing that exact proposal. Treat all four projects as used.

## Reproduction

Run `python3 -B -m unittest discover -s jetson/ista144` and `python3 -B -m jetson.ista144.report` offline. Follow the [device procedure](../../AGENTS.md#run-jetson-experiments-safely) for an approved live rerun. Verify the installed owner, credentials through the local health check, idle sessions, pinned libraries, profile, power mode, memory, disk and temperature. Use `python3 -B -m jetson.ista144.bundle "$scratch/NAME"` and stage only its contents into a new private directory below the runtime runs folder. Use `umask 077` and `nohup bash run >events 2>errors </dev/null &` from that directory. The [runner](screen.py) holds the workstation switch lock for the whole trial and restores the resident owner in a finally block. Require a zero exit, matching dispatch, both cache allocation lines per profile, passing guards, SSH, owner status and renewed authenticated gateway access.

Keep private files outside Git. On the workstation copy the events file and each block's synthetic responses under its original folder name. Inspect with `python3 -B -m jetson.ista144.review "$private" 0 32` for block zero at 32K. Only after inspection append `--reviewed DIGEST` with that review digest and save the JSON to the corresponding block's grades.json. Repeat for both profiles in all three blocks. Keep the two ten-layer cache allocation lines in each allocations.txt. Run the report with the private parent folder as argument. Export only verified timings, counts, hashes and grades. Never execute returned project code.
