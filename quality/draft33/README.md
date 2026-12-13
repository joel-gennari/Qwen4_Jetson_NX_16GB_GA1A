# Round 33 · Check a proposed decision

**All three conflicts produced one useful proposal. The planner also asked an unnecessary question on the clear control.** The [test criterion](PLAN.md) required both. This trial kept speculative drafting opt-in. [Round 34](../overlap34/README.md) measured the wait and made it automatic for supported Check task requests. Review the proposed rule before accepting it.

## What happened

| Request | Planner's interpretation | Plan | Proposal answer | Alternative answer |
| --- | --- | ---: | ---: | ---: |
| Theme | Asked which source governs. Proposed Cedar from the design brief unless explicitly overridden. | 7.23 s | Cedar 43 in 2.19 s | Birch 76 in 2.17 s |
| Region | Asked which region governs. Proposed North from operations. | 6.75 s | North 82 in 1.33 s | South 35 in 2.01 s |
| Export | Asked whose request takes precedence. Proposed the owner's Verbose mode. | 7.78 s | Verbose 97 in 1.49 s | Compact 24 in 2.04 s |
| Clear control | Asked which template was active despite the explicit instruction to use Maple. Proposed the first-listed template. | 9.75 s | No call | No call |

Every supplied code matched, including all three user overrides. The proposals express possible interpretations. We supplied no hidden preference that could establish any of them as the preferable choice. Even the control's invented rule would have picked Maple by coincidence.

The [ten measurements](../../results/2026-12-13/lab-33/run.json) show normal stops and reasoning signals throughout. All four plans were cold. Each of the six answers reused 13 tokens. Peak temperature reached 49.937 °C with 2,093 MiB or more available. The original boost process, hashes, loaded libraries, profile, idle slot, SSH access and health were verified afterward. The guard exited cleanly and released the lock.

## Scope and replay

[Four synthetic prompts](client.py) tested the [proposal planner](../../chat/early.py) directly on live 32K boost. We used greedy seed 1 and ordinary drafting. Check task used 256 reasoning tokens within 768. The collector forwarded visible content, the reasoning-presence flag and the stop signal to the real planner parser. Short used 512 within 3,072. On each conflict we sent the original plus the exact proposed assumption. The next call used the original plus only the alternative user instruction. Each call used [confirmed](../../chat/clarification.py) to append the decision. No conversation history was supplied. We reviewed all visible text and checked final values as strings after trimming outer whitespace. No generated code ran and no reasoning was retained.

The two answers ran sequentially in fixed order. This tests whether a different user instruction can supersede an earlier choice despite cache reuse. It does not measure browser cancellation, overlap with reading time or the value of guessing user intent on real projects. Test less explicit conflicts and more clear controls before expanding use.

From the project root, verify the frozen driver and planner prefix, then check the sanitized evidence.

```sh
out=results/2026-12-13/lab-33
shasum -a 256 -c "$out/frozen.sha256"
sed '/^class Draft:/,$d' chat/early.py | shasum -a 256 | diff - "$out/planner.sha256"
python3 -B -m unittest discover -s quality/draft33
```

For a private repeat follow the [live safeguards](../../AGENTS.md#run-jetson-experiments-safely) and [Round 32 driver layout](../public32/README.md#repeat-with-a-new-private-run). Omit the public data, notice and answer checker. Use this directory's client.py, early.py from chat, clarification.py, short.py, issues.py, transport.py and run. Verify each transferred file by hash and launch detached under the guard. After checking the service and reviewing every output privately, set `work` to the private Mac copy of the driver directory containing the same files plus exit, guard.csv, rows.jsonl and answers.private. Verify recorded strings and request hashes with the [collector](report.py). Keep raw replies private and inspect parser failures separately.

```sh
PYTHONPATH="$work" python3 -B -m quality.draft33.report "$work" > "$work/run.json"
```
