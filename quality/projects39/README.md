# Twenty project edits on a 16 GB Jetson

**Qwen4 with thinking solved 15/20 in 555 seconds. GA1A with thinking and Check task solved 18/20 in 513 seconds.** Each project supplied 16 short Python files. The model had to follow one entry point through imports, choose two owners among similar paths and return both new constant values as a JSON patch. Ten requests contained two competing rules. The other ten had complete requirements.

| Workflow | Clear | Conflicts | Both file paths correct | Complete | Total wait | Complete per hour¹ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Stock Qwen4 + Short thinking | 10/10 | 5/10 | 18/20 | 15/20 | 555.26 s | 97 |
| GA1A + Short thinking | 10/10 | 5/10 | 19/20 | 15/20 | 288.79 s | 187 |
| GA1A + Short thinking + Check task | 10/10 | 8/10 | 19/20 | **18/20** | 512.68 s | 126 |
| Same + optional Short review | 10/10 | 8/10 | 19/20 | 18/20 | 747.81 s | 87 |

¹ Extrapolated from summed request and simulated decision time. Excludes model loads, offline grading and real user time. Each project counts once. **15 → 18 is a 20% relative increase and a 15 percentage point gain.** The checked workflow took 7.7% less time than stock and 78% more time than unchecked GA1A. The second review added 235 seconds without recovering a project.

### What changed?

- **Engine speed.** With identical information, stock and GA1A both solved 15. They disagreed on two tasks. GA1A generated 32.44 vs 15.67 tokens/s, including thinking, and took 48% less time. All three blocks were faster. Raw answers started cold.
- **Decisions.** Check task asked about eight actual conflicts and one unnecessary shift value. Scripted replies followed the fixed answer key after three seconds. The model missed a conflict on the mixer but guessed the intended value. On audio the check returned a patch instead of a plan and the workflow stopped. Each checked answer reused just 13 prompt tokens. Planning took 277.37 s, user delay and cancellation 27.35 s, and the 19 answers 207.96 s.
- **Gains and losses.** Against stock the checked workflow recovered parcel, kiosk, stream and barn. Against GA1A alone it recovered parcel, kiosk, meter and barn. Both unchecked modes solved scanner. After clarification Qwen preserved the requested stride of 11 but changed the required first window from 15 to 12. Review changed it to 13, still wrong. All completed streams showed thinking. No token limit was reached.
- **Limits.** One observation per workflow per synthetic project, all from the same layout family. Only the interactive workflows received missing information. This does not measure navigation of a large checkout, tool use, applying patches or executing tests. The ten clear projects were already at ceiling. On a different [12-task workload](../stock35/README.md), stock and checked GA1A tied at six.

### Reproduce the scoring

The [plan](PLAN.md), [tasks](tasks.py), [key](keys.py) and [driver preparation](prepare.py) were frozen before the first request. We used the [Round 35 engines](../stock35/README.md) on Orin NX 16 GB, MAXN, IQ1_M, one 32K slot, greedy seed 1, 512 thinking tokens within 3,072, alternating blocks of 7, 7 and 6. The 256-token check and 512-token review are separate. All four server sessions exited cleanly, reached at most 51.625 °C and left at least 1,972 MiB available. The original boost profile, hashes, lock, private port and chat health were verified on return.

Use the [sanitized measurements](../../results/2026-12-13/lab-39/run.json) to replay the [summary](../../results/2026-12-13/lab-39/summary.json). The private collector replays each visible check through the original parser, verifies prompt and answer hashes, and grades strict JSON with distinct keys and integer values. It runs no model code. For another hardware comparison, use fresh tasks and the [isolated procedure](../../AGENTS.md#run-jetson-experiments-safely).

```sh
out=results/2026-12-13/lab-39
shasum -a 256 -c "$out/frozen.sha256"
python3 -B -m quality.projects39.report | diff - "$out/summary.json"
python3 -B -m unittest discover -s quality/projects39
```

The benchmark used the planner at `13b5381`. The new [component code](../components40/README.md) was tested separately. In an offline replay, following relative imports identified the two owners in all 20 supplied snapshots. The tracer saw the file layout during development. This replay measures file discovery alone and contributed no answers to the table.
