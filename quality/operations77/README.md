# Round 77 · Single-machine scheduling

**Use the [complete scheduling template](../calculation51/README.md#single-machine-scheduling) with `/calculate`.** Every decision is explicit. The helper checks the grammar, binds the job rows and runs a local priority queue. No inference is needed. It returns completion minutes in alphabetical job order. Keep other scheduling problems in ordinary chat.

## What failed on the Jetson

On [six new problems](questions.py), Qwen4 returned an answer array in every tool turn. The calculator needed a JSON object identifying the operation. Accepting an array as a tool result would have bypassed computation. The [planned comparison](PLAN.md) failed.

| [Measured first attempts](../../results/2026-12-16/lab-77/scheduling.json) | Correct | Wrong value | Format or invalid call | Cutoff | Input tokens | Request time |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Direct | 2/6 | 2 | 2 | 0 | 718 | 60.98 s |
| Ask Qwen4 for a schedule call | 0/6 | 0 | 6 | 0 | 1,414 | 79.28 s |

The [live test](trial.py) alternated order on idle boost72 with cold prompts and 512 thinking tokens inside 3,072. The guard saw 48.94 °C peak and 2,391 MiB minimum available RAM. Both arms used Short thinking. Most other calculator requests normally use Full. All six tasks are now used.

## Follow-up on the helper

The local [solver](../calculation51/solve.py) reproduced all six expected answers. A [separate check](test_trial.py) tried 120 additional seeded instances with shuffled rows and two to six jobs. Each output matched the unique legal schedule found by enumerating all job orders. Removing the tie rule led to rejection on all 120. A [minute-by-minute simulation](../calculation51/test_schedule.py) also matched the calculator on 216 three-job combinations. The browser and editor fixtures checked delivery of the result and the original inputs.

These are deterministic software tests. They measure a narrow explicit rule, independently of Qwen4’s ability to interpret other tasks. A solver cannot infer a different policy or silently change the output order. Remove `/calculate` to use ordinary chat.

Run `python3 -B -m unittest discover -s quality/operations77` and `python3 -B -m unittest discover -s quality/calculation51` from the repository root. The guarded model comparison used `python3 -B -m quality.operations77.trial NEW_PRIVATE_DIRECTORY` after [device checks](../../AGENTS.md#run-jetson-experiments-safely).
