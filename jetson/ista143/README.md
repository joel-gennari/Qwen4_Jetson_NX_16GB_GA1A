# Round 143 · ISTA 64K on the Orin NX 16 GB

**Historical 32K owner only.** On the [updated resident installation](../ista144/README.md) use `ga1a ask` or `ga1a chat` directly. The steps below describe the original experiment.

**Use 64K for a single large question.** Keep [resident 32K FP16](../../ga1a_os/ISTA_RESIDENT.md) for everyday use. The experimental 64K slot uses Q8_0 keys, values and index keys. It leaves the IQ2_S weights, BF16 lookup table and draft unchanged.

## Try one prompt

Use the source checkout on the prepared Mac and an idle reference board. Close other GA1A sessions first. Run `ga1a doctor` to check resident ISTA, the gateway, RAM and temperature. The command temporarily takes the only slot, pauses the API and rotates its access key. It sends all of stdin over SSH. Only supply text you intend to share. There are no file tools, automatic edits or saved conversations.

```sh
python3 -B -m jetson.ista143.ask < prompt.txt
ga1a doctor
```

The [launcher](ask.py) uses Standard thinking and batch 256. The server counts rendered input, including template overhead. It allows up to 64,512 tokens plus 1,024 for reasoning and reply combined. Each call starts cold. Allow several minutes for a large input plus model changes. Output appears after 32K restoration. The installed model menu and gateway still use their original profiles. If the connection drops, check [owner recovery](../../ga1a_os/ISTA_RESIDENT.md#switching-and-recovery) before retrying.

## Capacity and coding results

[Reviewed measurements](../../results/2026-12-20/lab-143/screens.json) from 20 December 2026. Cache includes the target and index, excluding the separate draft. RAM is the minimum available across one-second samples. Repair time sums six cold requests. Generation speed divides all generated tokens by summed generation time. Long times include the answer and exclude launch. The edit changes the final code. The repeat resends that edit in the same slot.

| Slot and cache | Batch | Cache MiB | RAM MiB | Solved | Repair s | Gen tokens/s | Long input | Cold s | Edit s | Repeat s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 32K FP16 | 512 | 800 | 1,362 | 5/6 | 124.55 | 35.65 | 31,721 | 114.97 | 2.41 | 1.05 |
| 32K Q8 | 512 | 425 | 1,737 | 5/6 | 124.87 | 33.99 | 31,721 | 116.16 | 3.02 | 1.62 |
| 40K Q8 | 512 | 531.25 | 1,701 | 5/6 | 124.67 | 34.08 | 39,911 | 146.37 | 2.53 | 1.12 |
| 48K Q8 | 512 | 637.5 | 1,714 | 5/6 | 124.83 | 34.04 | 48,101 | 177.89 | 2.42 | 1.03 |
| 64K Q8 | 512 | 850 | 1,319 | 5/6 | 124.98 | 33.96 | 64,481 | 240.73 | 2.66 | 1.22 |
| 64K Q8 | 256 | 850 | 1,551 | 5/6 | 124.87 | 33.99 | 64,481 | 322.82 | 3.88 | 2.35 |

All six short functions changed between FP16 and Q8. Every completed Q8 run produced the same six answers. All missed `highlight` on hidden checks. Each profile returned all three codes correctly on all three requests. At 64K batch 512 the server reused 64,225 and 64,477 tokens. These warm times require a continuing slot. The one-shot launcher releases it after every prompt.

Batch 512 left just 19 MiB above the 1,300 MiB acceptance floor at 64K. Select 256 for the experimental command given the 232 MiB larger observed margin. Single screens establish feasibility. Repeated filler and six used repairs cannot establish general long-code accuracy. Run matched alternating pairs before making throughput claims and use fresh multi-file repairs before changing defaults.

### Interrupted 48K screen

The [first attempt](../../results/2026-12-20/lab-143/interrupted.json) completed the repairs but lost connectivity during the first long read. Last logged progress was 45,581 of 48,101 tokens. The 318 intact samples showed at least 1,600 MiB and at most 45.406 °C. No exit receipt. Resident 32K returned on a new boot. Workstation battery and AC transitions coincided with the interruption and recovery. The cause remains unconfirmed. After verifying both installations and service health, the full screen ran again in a fresh directory. Only the completed run enters the table. The reboot may have changed available memory.

## Reproduce the screen

The hypothesis was that Q8 would recover about 375 MiB at 32K. Preserve every control solve, exact near-limit recall, checkpoint reuse within 512 tokens of input length, four-row dispatch, graph reuse and 1,300 MiB available. Keep the one-second 75 °C and 1,200 MiB guard. Restore the original resident on every controlled exit.

Run `python3 -B -m unittest discover -s jetson/ista143` and `python3 -B -m jetson.ista143.report` offline. For an authorised live test follow the [device checks](../../AGENTS.md#run-jetson-experiments-safely). Check the active resident, idle clients, manifests, profile, temperature, disk, RAM and other jobs. Stage `python3 -B -m jetson.ista143.bundle "$scratch/NAME"` into a new private directory under the board's runtime runs folder. From that directory launch one stage detached with `umask 077` and `nohup bash run q8_0 32 >events 2>errors </dev/null &`. The order here was Q8 32, f16 32, Q8 40, 48 and 64 at batch 512, then `q8_0 64 256`. Never overlap stages.

Require exit zero, restoration, an independent resident status check and gateway access. Inspect both target allocation lines and the monitor. Keep private answers, server logs and telemetry outside Git. Review the six answers on the Mac with `python3 -B -m jetson.ista134.grade "$private" traded` using the matching records.jsonl. Only after inspection repeat with `--grade-reviewed` to produce grades.json. Store the two ten-layer allocation lines in allocations.txt. Run the report with the private folder as an argument to check a single screen. Transfer only reviewed summaries. Never execute proposals.

## Launcher check

Run `python3 -B -m jetson.ista143.trace | python3 -B -m jetson.ista143.ask` only on an idle reference. The [synthetic module](trace.py) separates a pricing helper, its caller and the print statement with two groups of 1,600 constants. The threshold input seven takes the nine-unit branch, giving 7 × 9 + 5 = 68. At 41,677 rendered tokens the first reply was exactly `68` in 266.35 seconds including both switches. Resident status and doctor passed afterward. This is one used trace.
