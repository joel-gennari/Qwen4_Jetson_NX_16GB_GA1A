# Round 115 · Additional caller evidence

## Rules before inference

**Hypothesis** — A passing example may permit several incompatible interpretations of the contract. Giving the model two additional checked calls may correct more defects on the first attempt. On the six **used** [Round 114](../ista114/README.md) repairs, compare the same direct Off and specialist 512 requests before and after adding those calls. No other prompt or budget change. The primary comparison is ISTA specialist 512. Require a strict solve gain with no lost solves or additional delivery failures. Report speed separately. No default change on reused tasks.

The extra examples are the two former screening probes per task. None is part of the final checks. Freeze [two replacement probes](evidence.py) per task before inference, including a ranking cutoff splitting a tie. These probes are diagnostic since the earlier answers informed their design. Compare direct → specialist 512 on each model using the same replacement screen on both prompt versions. Stop after the first passing screen and count final failures without retry. Prefer the example-rich retry if it solves more with no losses and improves verified fixes/hour. Keep decisions distinct from Round 114.

Repeat the [Round 110 supervised procedure](../ista110/README.md#reproduce) with stage `evidence`, the [local freeze](../ista110/evidence.json) and fresh output paths. Keep the 2K settings, build, cold cache, greedy decoding, 1,024 total tokens, order of models, safety guard and recovery procedure unchanged. Compare solve counts on the same final tests. The old and new calls are in separate runs with different arm rotations, so do not attribute small timing differences to prompt wording. Roll back by omitting the two calls. Keep private responses outside Git and the owner gateway unchanged after recovery.

## 17 December 2026 · Keep the original prompt

[New first attempts](../../results/2026-12-17/lab-115/repairs/summary.json) · [Screen receipts](../../results/2026-12-17/lab-115/screens.json) · [Paired replay](../../results/2026-12-17/lab-115/summary.json)

| Model and policy | One example /6 | Three examples /6 |
| --- | ---: | ---: |
| ISTA direct | 1 | 1 |
| ISTA specialist 512 | 5 | 3 |
| ISTA direct → specialist, revised screen | 5 | 4 |
| GA1A direct | 2 | 2 |
| GA1A specialist 512 | 2 | 2 |
| GA1A direct → specialist, revised screen | 3 | 3 |

ISTA specialist 512 lost undo/redo and ranking. It still assumed that job indices follow time order. No setting solved scheduling. With one visible example, adding the tie-cutoff screen to the earlier direct-first policy recovered ranking, but took 141.3 seconds against 119.8 for specialist alone. With three examples the same policy took 149.2 seconds. The revised screen rejected all incorrect proposals it reached. Its design benefited from the earlier failures, so test it on new projects before generalising. Retain the original lab prompt. Prefer adding a trusted regression check for a known failure before changing the wording for every task.

One GA1A direct answer hit the token limit. The restricted grader blocked a GA1A specialist use of nonlocal. Neither arm had a thinking signal mismatch. Guard minimum 1,540 MiB, peak 49.312 °C. The original awake boost72, r88, ports, SSH, gateway smoke and experiment lock passed after recovery.

Run `python3 -B -m unittest discover -s quality/ista115` and `python3 -B -m quality.ista115.recheck` to verify the comparison. New screens require `--reviewed-private PATH` with reviewed review114 and review115 files and a fresh output directory.
