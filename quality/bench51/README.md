# Round 51 · Fixed benchmark samples

Use [the trial plan](../loop51/PLAN.md) for the selection and stopping rules. The samples support development comparisons on the same questions. Scores on subsets are separate from full benchmark scores.

| Suite key | Pinned records | Development | Confirmation | Transfer |
| --- | ---: | ---: | ---: | ---: |
| `humaneval` | 164 | 30 | 10 | 10 |
| `mbpp` | 378 | 30 | 10 | 10 |
| `gsm8k` | 1,319 | 50 | 10 | 10 |
| `ifeval` | 541 | 40 | 10 | 10 |

[Download and verify the data](../STANDARD_BENCHMARKS.md#download-and-verify) outside Git. Use the resulting `$work` directory. On every load the [adapter](data.py) checks the archive digest, counts and unique IDs. It omits all 12 [previous HumanEval IDs](../public32/prepare.py). IDs come from EvalPlus, the IFEval key or the zero-based GSM8K test row. Sort ascending by SHA-256 of UTF-8 `GA1A-51-20261214/{suite}/{id}`. Take development first, then confirmation, then transfer. Reserve the third sample for [model upgrade comparisons](../../portability/HARNESSES.md). Never optimize on either reserved sample. [Frozen hashes](frozen.json) cover the exact ordered JSON records including common task instructions. The public benchmark questions could have appeared in training.

## Prepare questions

From the source root, in the same shell, print the prompt records to a private file. Restarting produces the same records. Keep task IDs in the trial log only. Route and send only the prompt string.

```sh
python3 -B -m quality.bench51.data "$work" humaneval dev > "$work/tasks.jsonl"
python3 -B -m unittest discover -s quality/bench51
```

Python callers use `load(data_dir, suite, split)` from `quality.bench51.data`. The default split is `dev`. The other split is `confirm`. Each record has `id` and `prompt`. HumanEval+ and MBPP+ request complete Python code. GSM8K requests an explicit numeric last line. IFEval prompts remain unchanged. No tests, reference solutions, grading metadata or explanation fields are added.

## Score one policy

The [score adapter](score.py) accepts private JSONL, one `id` and one `answer` string per record. Keep first answers and reviews in separate files. A missing, duplicate or extra ID rejects the run. Include an empty answer for a documented nonresponse. Preserve text as received. Apply cutoff and other trial-level failures separately, even if a text check passes. Retain the original denominator.

- **GSM8K** compares exact decimal values on a single final `#### number` line. Optional sign, thousands separators in groups of three and decimal fractions are allowed. Currency, extra text, multiple answer lines and missing markers are parse failures.
- **IFEval** uses [Google's strict and loose scorers](../STANDARD_BENCHMARKS.md#run-and-grade). Score the selected `input.jsonl` and matching `responses.jsonl` in the export directory. Keep strict prompt accuracy primary. The collector verifies exact responses and instruction identities.
- **EvalPlus** exports `samples.jsonl` with `task_id` and the full response as `solution`. No fence extraction or code repair. Its separate `input.jsonl` contains the grading subset, including reference solutions. Do not copy scorer inputs to the inference runtime. For the [pinned evaluator](https://github.com/evalplus/evalplus/blob/26d6d00bb1fd0fa37f39c99d5290da67891d1c5e/evalplus/evaluate.py), the [HumanEval+ loader](https://github.com/evalplus/evalplus/blob/26d6d00bb1fd0fa37f39c99d5290da67891d1c5e/evalplus/data/humaneval.py) accepts `HUMANEVAL_OVERRIDE_PATH` and the [MBPP+ loader](https://github.com/evalplus/evalplus/blob/26d6d00bb1fd0fa37f39c99d5290da67891d1c5e/evalplus/data/mbpp.py) accepts `MBPP_OVERRIDE_PATH`. In the isolated grader set the corresponding variable to the full path to the exported input file before importing EvalPlus. Each sample needs both base and extended checks to pass. Keep the full external report private. Never run candidate or reference code on the Mac or Jetson.

Example commands assume completed responses in the private files shown. Run the appropriate external scorer between export and collection for IFEval or code. Use a fresh directory for every distinct sample, policy and attempt. Repeating an identical export is safe. Changed inputs at an existing destination are rejected.

```sh
python3 -B -m quality.bench51.score "$work" gsm8k dev "$work/gsm-answers.jsonl"
python3 -B -m quality.bench51.score "$work" ifeval dev "$work/if-answers.jsonl" --export "$work/if-run"
python3 -B -m quality.bench51.score "$work" ifeval dev "$work/if-answers.jsonl" --collect "$work/if-run/eval_results_strict.jsonl"
```

## Offline evidence · 14 December 2026

Verified all pinned downloads, repeated the eight split loads, tested all 1,319 numeric reference formats and exercised strict and loose IFEval collection with 40 placeholder responses each. Tested both EvalPlus export formats with inert text and collected synthetic status records. These checks exercised the adapters only. They establish no model accuracy.
