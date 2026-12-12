"""Mac only. Call score() after reviewing each independent synthetic reply."""
import ast
from collections import Counter
import json
import re

from quality.grade import grade
from quality.round16.cases import JSON_CHECKS
from quality.round16.holdout import HOLDOUT
from quality.round16.fixtures import FIXTURES, PARAMETERS

EXPECTED = {name: truth for name, _, _, truth in JSON_CHECKS + HOLDOUT}
FENCE = re.compile(r"\s*```(?:python|py)?\s*\n(.*?)```\s*", re.S)

# The existing worker checks the outer type but Python treats True == 1 and
# 2.0 == 2 inside lists/dictionaries. Validate nested types on a separate pass
# in the same sandbox, retaining every failure from the unmodified first pass.
INTEGER = "(isinstance(x, int) and not isinstance(x, bool))"
TYPES = {
    "compact_runs": f"isinstance(r, list) and all(isinstance(p, list) and all({INTEGER} for x in p) for p in r)",
    "row_peaks": f"isinstance(r, list) and all({INTEGER} for x in r)",
    "net_changes": f"isinstance(r, dict) and all({INTEGER} for x in r.values())",
    "allowed": "r is None or (isinstance(r, list) and all(isinstance(x, bool) for x in r))",
}


def report(results):
    counts = Counter(results)
    passed = counts["pass"]
    failures = set(counts) - {"pass"}
    status = "pass" if not failures else (next(iter(failures)) if len(failures) == 1 else "mixed")
    return dict(status=status, passed=passed, total=len(results),
                solved=passed == len(results), counts=dict(counts))


def invalid_constant(_):
    raise ValueError("Non-JSON constant")


def json_status(answer, truth):
    try:
        value = json.loads(answer, parse_constant=invalid_constant)
    except (ValueError, RecursionError):
        return "malformed_json"
    if type(value) is not list or not all(type(x) is int for x in value):
        return "wrong_json_type"
    return "pass" if value == truth else "wrong_json_value"


def signature_error(tree, name):
    if len(tree.body) != 1 or not isinstance(tree.body[0], ast.FunctionDef):
        return "signature"
    fn = tree.body[0]
    args = fn.args
    if (fn.name != name or args.posonlyargs or args.kwonlyargs or args.vararg or args.kwarg
            or args.defaults or tuple(a.arg for a in args.args) != PARAMETERS[name]):
        return "signature"
    if (fn.returns or any(a.annotation for a in args.args) or getattr(fn, "type_params", ())
            or fn.decorator_list or any(isinstance(n, (ast.AsyncFunctionDef, ast.Lambda, ast.AnnAssign))
                                        or isinstance(n, ast.FunctionDef) and n is not fn
                                        for n in ast.walk(fn))):
        return "unsupported"
    return None


def type_probe(tree, name):
    # Use AST formatting instead of interpolating raw model text in a wrapper.
    wrapper = ast.parse(
        f"def has_expected_type(*args):\n    r = {name}(*args)\n    return {TYPES[name]}\n"
    )
    wrapper.body[0].body.insert(0, tree.body[0])
    return ast.unparse(wrapper)


def score(name, answer, finish="stop"):
    """Return outcome labels and counts only. Never score timing-suite answers."""
    if name not in FIXTURES and name not in EXPECTED:
        raise ValueError("Unknown quality task")
    total = len(FIXTURES[name]) if name in FIXTURES else 1
    if finish != "stop":
        return report(["cutoff" if finish == "length" else "unexpected_stop"] * total)
    if name in EXPECTED:
        return report([json_status(answer, EXPECTED[name])])
    block = FENCE.fullmatch(answer)
    src = (block.group(1) if block else answer).strip()
    try:
        tree = ast.parse(src)
    except (SyntaxError, ValueError, RecursionError):
        return report(["parse"] * total)
    error = signature_error(tree, name)
    if error:
        return report([error] * total)
    cases = FIXTURES[name]
    results = grade(name, src, cases)
    if "pass" in results:
        typed = grade("has_expected_type", type_probe(tree, name), [(args, True) for args, _ in cases])
        for i, label in enumerate(typed):
            if results[i] == "pass" and label != "pass":
                results[i] = "wrong_output_type" if label == "wrong" else label
    return report(results)
