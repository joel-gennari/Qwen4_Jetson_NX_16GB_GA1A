# Can a local check catch Python mistakes that still compile?

**16 December 2026 · Workstation experiment only.** The [headless worker](../../ga1a_worker/recovery.py) can check Python syntax without executing an answer. A function that calls `sum(price)` when its argument is named `prices` compiles successfully. A second check can identify the missing name before asking a person to approve the edit.

The [probe](lint_probe.py) used 20 handwritten snippets. Each went through the existing syntax check. Only those that passed went to Ruff 0.14.10 on standard input. We enabled two rules, [undefined names](https://docs.astral.sh/ruff/rules/undefined-name/) and [undefined local variables](https://docs.astral.sh/ruff/rules/undefined-local/). Each invocation ran in an empty temporary directory with no project configuration, cache, automatic fixes or inline suppressions. No snippet was imported or executed.

| Handwritten examples | Rejected by syntax alone | Rejected with both checks |
| --- | ---: | ---: |
| Misspelled or undefined names and local variables | 0/8 | **8/8** |
| Invalid syntax | 2/2 | 2/2 |
| Correct examples | 0/6 | 0/6 |
| Valid Python with wrong logic | 0/4 | 0/4 |

All three passes on the same examples produced these counts. Median additional elapsed time per Ruff call was 6.66, 6.87 and 6.69 ms on the Mac, including process startup. The tool passed the initial screen of catching eight name errors, preserving the six controls and staying below 100 ms median. The repeated runs measure stability on these inputs. They do not establish how often Qwen4 makes these errors or whether showing the diagnostic leads to a correct repair.

To repeat from the repository root, supply an absolute path to a trusted Ruff 0.14.10 executable.

```sh
python3 -B -m quality.tool_reads.lint_probe /path/to/ruff
```

**Next test.** Keep this optional and outside the production worker. Compare the same candidate with and without a diagnostic on fresh synthetic multi-file repairs. Include dynamic names, existing warnings and valid modules that use imports from other files. Run the same check against the starting file to separate new findings. Give the model only the approved file, rule and location of a new diagnostic. Require independent caller checks, count lost solves, and keep tool errors separate from code failures. A lint pass alone cannot verify behaviour.
