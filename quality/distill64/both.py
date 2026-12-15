"""Repeat the combined solver only, charging the already measured interpreter."""
import hashlib
import json
from pathlib import Path
import shutil
import sys

from chat.specialists import FORMAT_REMINDER
from . import prepare, reminded, reminder, report, workflow


def jobs(original, split):
    # Same validation and private primary run as for the first two reminder arms.
    reminder.make_jobs(original, split)
    primary = json.loads((report.OUT/(split+'.json')).read_text())
    replies = iter(map(json.loads, (original/'answers.private').read_text().splitlines()))
    for source, row in zip(prepare.jobs(split), primary['results'], strict=True):
        requests = []

        def replay(stage, body):
            if stage == 'both':
                body['messages'].insert(0, dict(role='system', content=FORMAT_REMINDER))
                requests.append([stage, body])
            return next(replies), row['calls'][stage]['finish']

        workflow.run(source, replay)
        yield dict(id=source['id'], requests=requests)


def build(work, split, original):
    batch = list(jobs(original, split))
    prepare.build(work, split)
    shutil.copyfile(reminded.__file__, work/'workflow.py')
    (work/'jobs.json').write_text(json.dumps(batch, indent=2))
    manifest = work/'inputs.sha256'
    manifest.write_text(''.join(
        f'{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n'
        for p in sorted(work.iterdir()) if p != manifest))


def summary(split):
    primary, repeat, combined = (json.loads((report.OUT/(split+k+'.json')).read_text())
                                 for k in ('','-reminder','-both'))
    rows = []
    for a,b,c in zip(primary['results'], repeat['results'], combined['results'], strict=True):
        if not a['id'] == b['id'] == c['id']:
            raise ValueError('Mismatched cases')
        calls = dict(b['calls'], interpret=a['calls']['interpret'], **c['calls'])
        rows.append(dict(id=a['id'], calls=calls))
    totals = report.summary(dict(results=rows, guard=combined['guard']), arms=('both',))
    return dict(guard=combined['guard'], both=totals['both'])


if __name__ == '__main__':
    if len(sys.argv) == 1:
        print(json.dumps({k:summary(k) for k in ('dev','confirm')}, indent=2))
    else:
        mode, name, path, source = sys.argv[1:]
        if mode == 'build':
            build(Path(path), name, Path(source))
        elif mode == 'collect':
            batch = list(jobs(Path(source), name))
            data = report.collect(Path(path), name, expected=batch, dispatch=reminded.run)
            with (report.OUT/(name+'-both.json')).open('x') as f:
                print(json.dumps(data, indent=2), file=f)
            print(json.dumps(summary(name), indent=2))
        else:
            raise SystemExit('Use build or collect with SPLIT WORKDIR PRIMARY, or no arguments')
