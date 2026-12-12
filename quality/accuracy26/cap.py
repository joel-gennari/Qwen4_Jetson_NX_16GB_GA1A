"""Grade the cap replay after private review, or summarize the saved public evidence."""
import json
from pathlib import Path
import sys
from unittest.mock import patch

from quality.accuracy26.grade import grade
from quality.accuracy26.new_cases import NEW, jobs
from quality.accuracy26.prepare import NAMES
from quality.accuracy26.report import ROOT, check_guard, check_measurements, compare, digest, totals
from quality.direct25.cases import BANK


def review(private):
    with patch.dict(BANK, NEW):
        return grade(private, ('edits',))


def evaluate(run, root):
    check_guard(run)
    rows = run['rows']
    expected = [(name, data, mode) for i, (name, data) in enumerate(jobs())
                for mode in (('cap', 'edits') if i % 2 else ('edits', 'cap'))]
    sizes = {}
    for row, (name, data, mode) in zip(rows, expected, strict=True):
        check_measurements(row)
        controls = dict(mode=mode, name=name, width=4, penalty=1.5, cached=0, observed=False,
                        budget=0, route='edits', cap=1 if mode == 'cap' else -1,
                        prompt_sha256=digest(data['messages'][0]['content']))
        if (not controls.items() <= row.items()
                or sizes.setdefault(name, row['prompt_tokens']) != row['prompt_tokens']
                or not row['rounds'] > 0
                or not row['peak'] <= row['proposed'] <= row['peak'] * row['rounds']
                or not (row['peak'] == 1 if mode == 'cap' else 4 <= row['peak'] <= 48)):
            raise ValueError('Cap controls')
    summary = {k: v for k, v in run.items() if k != 'rows'}
    for key, names in [('replay', NAMES), ('fresh', NEW)]:
        group = [r for r in rows if r['name'] in names]
        summary[key] = compare(group, 'edits', 'cap')
        for mode in ('cap', 'edits'):
            summary[key][mode] = totals([r for r in group if r['mode'] == mode])
    for mode, width in [('cap', 1), ('edits', 4)]:
        old = json.loads((root/f'depth{width}.json').read_text())['rows']
        ref = {r['name']: r for r in old if r['mode'] == 'edits' and r['penalty'] == 1.5}
        arm = [r for r in rows if r['name'] in NAMES and r['mode'] == mode]
        for k in ('answer_sha256', 'status'):
            summary['replay'][f'changed_{k}_vs_depth{width}'] = [
                r['name'] for r in arm if r[k] != ref[r['name']][k]]
    return summary


if __name__ == '__main__':
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT
    path = root/'cap.json'
    if len(sys.argv) == 3:
        data = review(Path(sys.argv[2]))
        evaluate(data, root)
        with path.open('x') as stream:
            print(json.dumps(data, indent=2), file=stream)
    print(json.dumps(evaluate(json.loads(path.read_text()), root), indent=2))
