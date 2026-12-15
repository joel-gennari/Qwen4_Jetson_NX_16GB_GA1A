# Round 69 · Two live projects across worker restarts

The 16 GB Jetson completed two new six-step jobs on the first attempt at each file. Each job resumed in a second worker process. A separate application read the resulting JSON and passed **20 of 20 cases**. Both original briefs were unchanged.

| Job | First attempts accepted | Retries | Application cases | Job time | Generation tokens/s |
| --- | ---: | ---: | ---: | ---: | ---: |
| Ferry pricing | 6/6 | 0 | 10/10 | 29.14 s | 34.21 |
| Audio routing | 6/6 | 0 | 10/10 | 26.07 s | 36.83 |

The ferry job preserved port codes with leading zeros, assigned zones and calculated fares, passes, fees and invoices. The audio job assigned channels to buses and calculated rates, buffers, reserves and limits. The application tested the last main buffer, first reserve block and first rejected block on both buses.

## What the checks established

We froze [two synthetic projects and the scoring code](client.py) with a [plan](PLAN.md) and [hashes](../../results/2026-12-15/lab-69/project.sha256). The first four edits in each job had exact object checks. The last two only needed the field names for worker acceptance. A separate program checked all six typed objects and their behaviour. Neither the answer keys nor the cases appeared in model inputs. Only the data passed into trusted code. No model-generated code ran.

In the [local controls](test_projects.py) the independent checks caught every single-file reversal and a deliberate false completion in each project. Both live jobs passed the same independent checks. Retain independent verification for any job where the worker only checks part of the requirement. Future tests should include larger changes to code with separately reviewed behavioural checks and less explicit plans.

The [two measurements](../../results/2026-12-15/lab-69/rows.jsonl) include every attempt. Generation produced 1,365 tokens in 38.506 seconds, or **35.45 tokens/s**, including thinking. Total job time was 55.22 seconds. These small JSON tasks use a different workload from the sustained coding benchmark. The [one-second samples](../../results/2026-12-15/lab-69/guard.csv) peaked at 45.75 °C and stayed at or above 2,082 MiB available. The guard exited successfully and the same boost process was healthy and idle afterwards. All trial files on the device were removed.

## Reproduce the controls

Run from the source root. The local tests use a loopback fixture.

```sh
python3 -B -m unittest discover -s quality/projects69
shasum -a 256 -c results/2026-12-15/lab-69/project.sha256
```

For a development replay, use the [guarded Jetson procedure](../../AGENTS.md#run-jetson-experiments-safely) and [bundle instructions](PLAN.md). Both projects are now used. Reserve fresh tasks for independent comparisons.
