# Round 74 · Can Qwen4 use the retrieved caller?

On eight additional synthetic Python projects, a direct question asked for an integer passed by a caller and the resulting value returned by an imported function. All eight projects used an alias and five distracting files. Each arm saw up to four files with the same source budget. The index-only ranking missed the caller in every case. [Import tracing](../usage74/README.md) included both lines in every case. The question, client settings and answer limit were identical within each pair.

| [Strict grade](callers.py) | Correct JSON | Uncached input tokens | Request time |
| --- | ---: | ---: | ---: |
| [Index](../../results/2026-12-16/lab-74/caller.json) | 0/8 | 1,692 | 85.93 s |
| Index plus tracing | 2/8 | 1,687 | 23.83 s |
| [Index with format reminder](../../results/2026-12-16/lab-74/guided.json) | 0/8 | 1,916 | 50.75 s |
| Index plus tracing with format reminder | **8/8** | 1,911 | 24.56 s |

All replies finished normally. Six traced answers wrapped the correct pair in a JSON code fence. A [diagnostic](guided.py) stripping only a single complete fence gave 8/8 with tracing and 0/8 without. The first two rows retain the [original grade](PLAN.md). We then repeated the same eight pairs with the existing format reminder appended to each prompt. This follow-up measures delivery on the same inputs. These related tasks deliberately favour direct import evidence. They give no estimate of success on general coding or unstructured questions.

Use the [local preview](../../index/README.md#find-a-python-definition-and-caller) for known Python names. Inspect the proposed paths first. The trial supplied reviewed synthetic excerpts directly to Qwen4. It excludes Cline approvals, file transport and user wait time. No generated code ran. Both guarded jobs used the same 32K boost72 model, one slot, Short thinking and cold prompts. Peak sampled temperature was 47.281 °C and at least 2,170 MiB remained available. The Jetson stayed on the same healthy service.

Run `python3 -B -m unittest discover -s quality/tools74` locally. For an authorised replay follow the [device procedure](../../AGENTS.md#run-jetson-experiments-safely) and the [plan](PLAN.md). Use `python3 -B -m quality.tools74.guided NEW_PRIVATE_DIRECTORY` for the follow-up, using a fresh directory for each run.
