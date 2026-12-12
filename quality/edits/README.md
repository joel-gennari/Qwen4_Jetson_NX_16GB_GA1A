# Writing edits without executing model output

This suite asks the model to write replacement lines in Python, C++17 and JavaScript. It complements the [multiple-choice repairs](../repairs/README.md) and the [three Python regressions](../README.md). The three development examples exercise the response format. Reserve the 18 held-out problems for a predeclared comparison. Each language has six, including one two-file change. The 31 marked lines cover simple edits, bugs and interacting conditions. The mini-projects are synthetic.

## Offline use

Run from the repository root. The example uses a handwritten answer to one development task.

```sh
python3 -B -m unittest discover -s quality -p test_edits.py
python3 -B - <<'PY'
from quality.edits import prompts, grade
print(prompts()["py_batches"])
print(grade("py_batches", '{"A":"return -(-n // size)"}'))
PY
```

The [manifest](frozen.sha256) freezes both the [cases](cases.py) and the [renderer and grader](__init__.py). Each call verifies the files. Only the rendered prompt goes to inference. Keep reference lines and expected behavior on the grading machine. Pass the final content and finish reason to `grade(task_id, final_text, finish)`. It returns counts and flags, without writing files, executing code or echoing model output. Discard reasoning. Record only its presence.

## How to score

- **Format** requires a JSON object with exactly one nonblank single-line string per marker. Duplicate keys, markdown and extra fields fail. A valid object cut off at the token limit still counts as a cutoff and receives no credit. Record incomplete streams and unsupported finish reasons separately as errors.
- **Edit** counts changed lines and lines that exactly match a reviewed alternative after trimming outer spaces and tabs. Only a normal stop with every line matching counts as `matched`. Report the task count and line count separately.
- **Behavior** uses 42 hand-traced examples on held-out tasks. Each entry records input, original result and target result. A reviewed complete patch inherits the target outcomes. A verbatim no-op inherits the original outcomes. All other changes, including partial matches and equivalent alternate spellings, require review and receive no automatic behavior score. Invalid answers and cutoffs also leave every example unscored. Report `passed`, `failed`, `unscored` and `review` separately. This lookup cannot establish functional correctness for arbitrary code.

Before comparing modes, exercise the runner with `prompts("dev")`, then freeze settings, order, stop conditions and decision rules. Use `prompts("heldout")` for the independent evaluation. Keep all 18 tasks in the denominator. Alternate order between paired settings, reverse on repeat and use the same prompt, sampling, token ceilings and cache conditions except for the single variable under study. Record request time, first final text, generated tokens, cutoffs, signal mismatches and errors alongside scores. Follow the [guard and rollback rules](../../AGENTS.md). Keep the held-out references fixed after seeing outputs. A gain in strict matches alone cannot justify a default change when unresolved answers could reverse the result.
