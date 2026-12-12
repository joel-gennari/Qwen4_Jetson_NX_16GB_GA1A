"""Render synthetic edit requests and check final answers without running them."""
import hashlib
import json
from pathlib import Path

from .cases import DEV, HELDOUT

HERE = Path(__file__).resolve().parent
SPLITS = {"dev": DEV, "heldout": HELDOUT}
LANGUAGES = {"py": "Python 3", "cpp": "C++17", "js": "JavaScript ES2022"}


def verify():
    for name in ("cases.py", "__init__.py"):
        digest = hashlib.sha256((HERE / name).read_bytes()).hexdigest()
        if f"{digest}  {name}" not in (HERE / "frozen.sha256").read_text().splitlines():
            raise ValueError(f"Frozen edit suite changed: {name}")


def prompts(split="dev"):
    verify()
    return {
        task: (
            f"{LANGUAGES[task.split('_')[0]]}. {edit.request}\n\n{edit.source}\n\n"
            "Replace each line marked with a capital letter and |. Reply only with a JSON "
            "object mapping each marker letter to one complete replacement line. Omit markers "
            "and indentation from the values. Keep variable names, spacing style and all "
            "unaffected code. No extra keys, comments or markdown."
        ) for task, edit in SPLITS[split].items()
    }


def originals(edit):
    return {line[0]: line[2:].strip() for line in edit.source.splitlines()
            if line[1:2] == "|"}


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Duplicate marker")
    return obj


def _parse(text, before):
    if not isinstance(text, str) or len(text) > 16384:
        return None
    try:
        patch = json.loads(text, object_pairs_hook=_unique)
    except (ValueError, RecursionError):
        return None
    if not isinstance(patch, dict) or patch.keys() != before.keys():
        return None
    for line in patch.values():
        if not isinstance(line, str) or not line.strip() or line.splitlines() != [line]:
            return None
    return {k: v.strip(" \t") for k, v in patch.items()}


def grade(task_id, final_text, finish="stop"):
    """Compare only whole patches with reviewed outcomes. Never echo answers."""
    verify()
    if finish not in ("stop", "length"):
        raise ValueError("Incomplete or unsupported response")
    edit = DEV[task_id] if task_id in DEV else HELDOUT[task_id]
    before = originals(edit)
    patch = _parse(final_text, before)
    changed = matched = passed = failed = 0
    review = False
    if patch is not None and finish == "stop":
        changed = sum(patch[k] != before[k] for k in before)
        matched = sum(patch[k] in accepted
                      for k, accepted in zip(before, edit.replacements, strict=True))
        if matched == len(before):
            passed = len(edit.witnesses)
        elif changed == 0:
            failed = sum(old != target for _, old, target in edit.witnesses)
            passed = len(edit.witnesses) - failed
        else:
            review = True
    return dict(valid=patch is not None, cutoff=finish == "length", finish=finish,
                lines=len(before), matched_lines=matched, changed_lines=changed,
                matched=matched == len(before), review=review,
                passed=passed, failed=failed, unscored=len(edit.witnesses) - passed - failed)
