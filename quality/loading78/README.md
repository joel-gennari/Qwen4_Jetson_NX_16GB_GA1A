# Round 78 · Load a calculator operation on demand

Use [`/calculate @calc`](../calculation51/README.md#load-one-operation) or another selector to restrict one calculation when you already know the operation. Ordinary `/calculate` keeps its existing menu. On this small trial, selecting one operation reduced input tokens by **37.7%** but lost correct answers. Keep selection explicit.

## First attempts on the Jetson

The [12 questions](questions.py) include two per original operation. The control already filters descriptions by available sources. In the second arm the operator provided the intended operation, which also reduced the text sent to Qwen4. Neither arm needed a discovery turn. The same complete questions went to both, alternating order. Each ran cold with 512 thinking tokens within 3,072 on boost72. Routine model-assisted calculator requests use Full. The guard recorded 50.47 °C peak and 2,332 MiB minimum available RAM.

| [Checked requests](../../results/2026-12-16/lab-78/selection.json) | Correct | Invalid | Wrong operation | Skip | Cutoff | Input tokens | Request time |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ordinary menu | 10/12 | 1 | 1 | 0 | 0 | 3,634 | 162.55 s |
| Selected operation | 7/12 | 4 | 0 | 1 | 0 | 2,264 | 103.32 s |

No validated call for the requested operation returned an incorrect value. The [planned test](PLAN.md) failed because selection gained one solve and lost four. The smaller menu reduced the time for these particular questions. The run measured neither prompt cache reuse nor general Cline tool discovery. GA1A controls calculator descriptions, while Cline owns its XML catalogue.

## Local replay after inspecting the misses

Three selected calls contained an exact copy of a source string instead of its reference. The [solver](../calculation51/solve.py) now accepts such a copy only for explicit `@runs` or `@stride` when it matches one extracted input in full. It computes from the source and shows the bound reference. Changed strings and unknown reference IDs fail. Unqualified requests keep their original behaviour. [Tests](../calculation51/test_loading.py) cover exact and altered copies, wrong operations and malformed selectors.

Replaying the same replies locally with that change gave **10/12 for each arm**. Two tasks improved and two regressed. A request for run lengths still used a character absent from its input and one probability request skipped. The equal total needs confirmation on unseen problems before changing defaults.

From the repository root, run `python3 -B -m unittest discover -s quality/loading78` for grading tests. The [trial](trial.py) used `python3 -B -m quality.loading78.trial NEW_PRIVATE_DIRECTORY` after the [device procedure](../../AGENTS.md#run-jetson-experiments-safely). Its `replay` function checks the same private replies without inference. In the public measurements, `outcome` is the original strict grade and `replay` is the subsequent local grade. These questions are used.
