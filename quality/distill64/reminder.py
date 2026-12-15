"""Stage only the two prompted solver requests after verifying the original runs."""
import hashlib
import json
from pathlib import Path
import shutil
import sys

from chat.specialists import FORMAT_REMINDER
from . import prepare, report, workflow, reminded


def make_jobs(original, split):
    # Validate the exact transcript, calls and handoff text by their hashes.
    primary = report.collect(original, split)
    if primary != json.loads((report.OUT/(split+'.json')).read_text()):
        raise ValueError('Changed primary evidence')
    texts = iter(map(json.loads, (original/'answers.private').read_text().splitlines()))
    result = []
    for i, (job, row) in enumerate(zip(prepare.jobs(split), primary['results'], strict=True)):
        requests = {}

        def replay(stage, body):
            text = next(texts)
            if stage in ('direct','distilled'):
                body['messages'].insert(0, dict(role='system', content=FORMAT_REMINDER))
                requests[stage] = body
            return text, row['calls'][stage]['finish']

        workflow.run(job, replay)
        order = ('distilled','direct') if i % 2 else ('direct','distilled')
        result.append(dict(id=job['id'], requests=[[k, requests[k]] for k in order if k in requests]))
    return result


def build(work, split, original):
    jobs = make_jobs(original, split)
    prepare.build(work, split)
    shutil.copyfile(Path(reminded.__file__), work/'workflow.py')
    (work/'jobs.json').write_text(json.dumps(jobs, indent=2))
    manifest = work/'inputs.sha256'
    manifest.write_text(''.join(
        f'{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n'
        for p in sorted(work.iterdir()) if p != manifest))


def collect(work, split, original):
    jobs = make_jobs(original, split)
    return report.collect(work, split, expected=jobs, dispatch=reminded.run)


def summary(split, data):
    primary = json.loads((report.OUT/(split+'.json')).read_text())
    pairs = []
    for a, b in zip(primary['results'], data['results'], strict=True):
        if a['id'] != b['id']:
            raise ValueError('Unmatched trial')
        pairs.append(dict(id=a['id'], calls=dict(b['calls'], interpret=a['calls']['interpret'])))
    result = report.summary(dict(results=pairs, guard=data['guard']), arms=('direct','distilled'))
    result['reused_interpretations'] = len(pairs)
    result['calls'] -= len(pairs)
    result['routes'] = dict(report.Counter(
        c['route'] for r in data['results'] for c in r['calls'].values()))
    return result


if __name__ == '__main__':
    mode, name, workdir, primary = sys.argv[1:]
    if mode == 'build':
        build(Path(workdir), name, Path(primary))
    elif mode == 'collect':
        data = collect(Path(workdir), name, Path(primary))
        with (report.OUT/(name+'-reminder.json')).open('x') as f:
            print(json.dumps(data, indent=2), file=f)
        print(json.dumps(summary(name, data), indent=2))
    else:
        raise SystemExit('Use build or collect')
