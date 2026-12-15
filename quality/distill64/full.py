"""Change only the two solver ceilings. Keep the exact earlier handoffs."""
import hashlib
import json
from pathlib import Path
import sys

from . import both, reminded, reminder, report


def jobs(original, split):
    short = reminder.make_jobs(original, split)
    combined = both.jobs(original, split)
    for i, (a, b) in enumerate(zip(short, combined, strict=True)):
        requests = [(k, v) for k,v in a['requests'] + b['requests'] if k != 'direct']
        if i % 2:
            requests.reverse()
        for _, body in requests:
            body.update(reasoning_budget_tokens=1536, max_tokens=2048)
        yield dict(id=a['id'], requests=[list(pair) for pair in requests])


def build(work, split, original):
    reminder.build(work, split, original)
    (work/'jobs.json').write_text(json.dumps(list(jobs(original, split)), indent=2))
    manifest = work/'inputs.sha256'
    manifest.write_text(''.join(
        f'{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n'
        for p in sorted(work.iterdir()) if p != manifest))


def summary(split):
    primary, short, combined, full = (json.loads((report.OUT/(split+k+'.json')).read_text())
                                      for k in ('','-reminder','-both','-full'))
    changed = []
    rows = []
    for a,b,c,d in zip(*(x['results'] for x in (primary,short,combined,full)), strict=True):
        if not a['id'] == b['id'] == c['id'] == d['id']:
            raise ValueError('Mismatched cases')
        for key, old in [('distilled',b),('both',c)]:
            if old['calls'].get(key,{}).get('answer_sha256') != d['calls'].get(key,{}).get('answer_sha256'):
                changed.append([d['id'],key])
        calls = dict(d['calls'], direct=b['calls']['direct'], interpret=a['calls']['interpret'])
        rows.append(dict(id=a['id'], calls=calls))
    totals = report.summary(dict(results=rows, guard=full['guard']), arms=('distilled','both'))
    return dict(guard=full['guard'], changed=changed,
                distilled=totals['distilled'], both=totals['both'])


if __name__ == '__main__':
    if len(sys.argv) == 1:
        print(json.dumps({k:summary(k) for k in ('dev','confirm')}, indent=2))
    else:
        mode, name, path, source = sys.argv[1:]
        if mode == 'build':
            build(Path(path), name, Path(source))
        elif mode == 'collect':
            data = report.collect(Path(path), name, expected=list(jobs(Path(source),name)),
                                  dispatch=reminded.run)
            with (report.OUT/(name+'-full.json')).open('x') as f:
                print(json.dumps(data, indent=2), file=f)
            print(json.dumps(summary(name), indent=2))
        else:
            raise SystemExit('Use build or collect with SPLIT WORKDIR PRIMARY, or no arguments')
