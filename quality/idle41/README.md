# Idle review · What a local check can catch

**The first version flagged 10 of 16 planted faults. A parser fix increased that to 12 on the same examples.** Both versions stayed quiet on all eight correct replies. These are hand-authored development fixtures. The results measure automatic warnings. No model or human repaired answers in this screen.

| Example type | Faulty replies | First run flagged | Development replay flagged | Correct replies flagged |
| --- | ---: | ---: | ---: | ---: |
| Python call arguments | 5 | 4 | 4 | 0/3 |
| Python return values | 6 | 4 | 4 | 0/2 |
| JSON syntax or extra prose | 2 | 2 | 2 | — |
| JSON file paths or values | 3 | 0 | 2 | 0/3 |
| **Total** | **16** | **10** | **12** | **0/8** |

The [frozen plan](PLAN.md), [24 two-file cases](fixtures.py) and [labels](key.py) predate implementation. Each example includes a question, two supplied files and an authored reply. Without the detector no automatic warning appears. The [replay](report.py) sends only the visible inputs to the checker and scores the warning category separately against the label. Both runs reported zero wrong reasons. We checked repeatability with two inspections of each case.

**What failed.** The [first run](../../results/2026-12-13/lab-41/initial.json) missed two explicit JSON key mismatches. A parser stripped whitespace and then expected a leading space. Removing that expectation fixed both on the [same cases](../../results/2026-12-13/lab-41/summary.json). Four faults still went unreported. One unpacked a tuple into a call. Another violated an untested cap. A third needed floating-point rounding. The fourth swapped the values at two valid paths.

## Scope

The [local checker](../../chat/idle_checks.py) makes no model requests. It inspects the visible reply and previously supplied text in memory. It never runs an answer or imports its code. A finding names one possible problem, cites evidence and suggests what to check. Silence is inconclusive.

- For a single Python function and direct integer assertions such as `assert fee(3) == 7`, it checks whether the call fits the proposed parameters. If the function only returns a simple integer expression, substitution can expose a conflicting value. A caller mismatch takes priority. Supplied source assertions are considered only when the request says to keep tests passing.
- For a request such as “Return only a JSON object with exactly these keys: a.py, b.py.” it checks syntax, top-level type and the explicit keys. It does not infer required files from other text or validate the values.
- The checks intentionally skip many forms, including large inputs, multiple definitions, decorators, variadic signatures, dynamic argument unpacking and calls inside arithmetic. Supplied assertions may themselves be stale. Verify the intended behavior before accepting a correction.

The [idle review proposal](../IDLE_REVIEW.md) calls for further tests of real model errors, manual review, user time, interruptions, and verified fixes per hour. This local screen alone supports an opt-in diagnostic. It cannot justify an automatic repair or a second background model request.

## Recheck from the repository root

```sh
out=results/2026-12-13/lab-41
shasum -a 256 -c "$out/frozen.sha256" "$out/checker.sha256"
python3 -B -m quality.idle41.report | diff - "$out/summary.json"
python3 -B -m unittest discover -s quality/idle41
python3 -B -m unittest discover -s chat -p test_idle_checks.py
```

The archived `initial.sha256` identifies the earlier checker. The current implementation also skips JSON inputs with more than 128 opening braces and brackets combined to limit parser work.
