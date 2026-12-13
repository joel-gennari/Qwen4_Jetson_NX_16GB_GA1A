"""Replay authored first replies. Grades never enter the detector."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from chat.idle_checks import inspect_answer
from quality.idle41.fixtures import CASES
from quality.idle41.key import KEY

OUT = Path('results/2026-12-13/lab-41')
TITLES = {
    'Caller mismatch': 'caller',
    'Example does not match': 'value',
    'JSON keys differ': 'keys',
    'JSON format mismatch': 'format',
}


def verify():
    for line in (OUT/'frozen.sha256').read_text().splitlines():
        expected, path = line.split()
        if sha256(Path(path).read_bytes()).hexdigest() != expected:
            raise ValueError('Frozen input changed')
    if len(CASES)!=24 or len(KEY)!=24 or {name for name,*_ in CASES} != KEY.keys():
        raise ValueError('Mismatched fixtures and independent labels')


def report():
    verify()
    rows = []
    for name, question, answer, context in CASES:
        finding = inspect_answer(question, answer, context)
        if finding!=inspect_answer(question, answer, context):
            raise ValueError('Nondeterministic warning')
        predicted = TITLES[finding['title']] if finding else None
        label, _ = KEY[name]
        if not predicted:
            outcome = 'quiet' if label=='ok' else 'missed'
        elif label=='ok':
            outcome = 'false_alert'
        else:
            outcome = 'flagged' if label==predicted else 'wrong_reason'
        rows.append(dict(case=name, fault=label, alert=predicted, outcome=outcome))
    counts = Counter(row['outcome'] for row in rows)
    faults = sum(row['fault']!='ok' for row in rows)
    passed = counts['flagged']*2 >= faults and counts['false_alert']==counts['wrong_reason']==0
    return dict(fixtures=len(rows), authored_faults=faults, baseline_automated_alerts=0,
                local_alerts=sum(bool(row['alert']) for row in rows),
                flagged=counts['flagged'], missed=counts['missed'], false_alerts=counts['false_alert'],
                wrong_reasons=counts['wrong_reason'], quiet_controls=counts['quiet'],
                detector_screen_passed=passed, cases=rows)


if __name__=='__main__':
    print(json.dumps(report(), indent=2))
