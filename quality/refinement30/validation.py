"""Run only on reviewed synthetic answers. Never run generated text in this process."""
from collections import Counter
from itertools import product
import json
from pathlib import Path
import sys
from time import monotonic

from quality.direct25.grade import replacement
from quality.grade import grade
from quality.refinement30.cases import fixtures
from quality.refinement30.prepare import notes_from, outputs, solving
from quality.refinement30.test_independent import expected


def domain():
    samples = fixtures()
    used = {(tuple(xs), k) for xs, k in samples[:42]}
    used.update((tuple(xs[j::2]), k) for xs, k in samples[42:] for j in (0, 1))
    for length in range(5):
        for xs in product((-2, -1, 0, 1, 2, 41), repeat=length):
            for k in range(1, 6):
                if (xs, k) not in used:
                    yield list(xs), k


def validate(work, primary):
    cases = [(args, expected(*args)) for args in domain()]
    prompts = solving(notes_from(work/'prep'))
    answers = outputs(work/'solve', prompts)
    results = []
    for (row, answer), scored in zip(answers, primary['solve']['rows'], strict=True):
        if any(scored[key] != value for key, value in row.items()):
            raise ValueError('Primary score does not match the collected answer')
        if scored['status'] != 'pass':
            continue
        name = row['name']
        src = replacement(name, answer)
        if not src or row['finish'] != 'stop' or scored['checks'] != ['pass'] * 82:
            raise ValueError('Invalid primary solve')
        tests = [(args, scores[name]) for args, scores in cases]
        start = monotonic()
        checks = grade(name, src, tests)
        elapsed = monotonic() - start
        if set(checks) & {'timeout', 'resource-limit', 'unsupported', 'signature', 'parse'}:
            raise RuntimeError('Check restricted worker')
        results.append(dict(name=name, arm=row['arm'], answer_sha256=row['answer_sha256'],
                            counts=dict(Counter(checks)), grade_s=round(elapsed, 6)))
    return dict(cases=len(cases), rows=results)


if __name__ == '__main__':
    root, evidence, out = map(Path, sys.argv[1:])
    report = validate(root, json.loads(evidence.read_text()))
    with out.open('x') as stream:
        print(json.dumps(report, indent=2), file=stream)
