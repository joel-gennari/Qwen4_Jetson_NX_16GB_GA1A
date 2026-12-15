"""Replay three private synthetic handoffs with controlled edits. No answer text exported."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import shutil
import sys

from quality.distill64 import prepare, reminded, reminder, report
from .trial import OUT

EDITS = {
    'seabirds': ('dropping any code that appears more than once', 'dropping later repeats'),
    'mural': ('around the outside of', 'around the inside edge of'),
    'byline': ('use their surnames', 'use only their surnames (exclude given names)'),
}


def variant(body, before, after):
    changed = deepcopy(body)
    last = changed['messages'][-1]
    if last['role'] != 'user' or last['content'].count(before) != 1:
        raise ValueError('Expected a unique target')
    last['content'] = last['content'].replace(before, after)
    return changed


def one_copy(body, fixed):
    suffix = '\n\nFixed material:\n' + fixed
    return variant(body, suffix + suffix, suffix)


def jobs(original):
    batch = reminder.make_jobs(original, 'confirm')
    for case, job in zip(prepare.cases('confirm'), batch, strict=True):
        key = case['id']
        if key not in EDITS:
            # Preserve positional matching against the original bank in report.collect.
            job['requests'] = []
            continue
        control = dict(job['requests'])['distilled']
        edited = variant(control, *EDITS[key])
        pair = [['control', control], ['edit', edited]]
        if key == 'byline':
            pair.reverse()
        if key == 'seabirds':
            pair.extend([['edit_once', one_copy(edited, case['fixed'])],
                         ['control_once', one_copy(control, case['fixed'])]])
        job['requests'] = pair
    return batch


def build(root, original):
    batch = jobs(original)
    prepare.build(root, 'confirm')
    shutil.copyfile(reminded.__file__, root/'workflow.py')
    (root/'jobs.json').write_text(json.dumps(batch, indent=2))
    manifest = root/'inputs.sha256'
    manifest.write_text(''.join(
        f'{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n'
        for p in sorted(root.iterdir()) if p != manifest))


def collect(root, original):
    data = report.collect(root, 'confirm', expected=jobs(original), dispatch=reminded.run)
    data['results'] = [r for r in data['results'] if r['calls']]
    prior = json.loads((report.OUT/'confirm-reminder.json').read_text())
    baseline = {r['id']: r['calls']['distilled'] for r in prior['results']}
    for item in data['results']:
        control = item['calls']['control']
        old = baseline[item['id']]
        if old['prompt_sha256'] != control['prompt_sha256']:
            raise ValueError('Control input changed')
        item['stable'] = old['answer_sha256'] == control['answer_sha256']
    return data


if __name__ == '__main__':
    mode, path, source = sys.argv[1:]
    if mode == 'build':
        build(Path(path), Path(source))
    elif mode == 'collect':
        data = collect(Path(path), Path(source))
        with (OUT/'diagnostic.json').open('x') as f:
            print(json.dumps(data, indent=2), file=f)
        for r in data['results']:
            print(r['id'], r['stable'], {k: v['grade'] for k, v in r['calls'].items()})
    else:
        raise SystemExit('Use build or collect')
