"""Build a private live bundle with no grading fields."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

SMOKE = (dict(id='proof', split='smoke', turns=(
    'I am checking the print run. I used to want every proof but today only the signed ones count. '
    'The other thing I mentioned about the poster can wait. Which proof has the lowest number?',
    'Sorry, make it the highest number among those we want today. Just give the exact proof ID, nothing else.'),
    ideal='Give only the ID of the highest numbered signed proof.',
    fixed='P11 signed\nP14 unsigned\nP09 signed', expected='P11', anchors=('signed',)),)


def cases(split):
    if split == 'smoke':
        return SMOKE
    from .bank import CASES
    chosen = tuple(c for c in CASES if c['split'] == split)
    if not chosen:
        raise ValueError(split)
    return chosen


def jobs(split):
    groups = ['direct', 'interpret', 'ideal']
    for i, case in enumerate(cases(split)):
        order = groups[i%3:] + groups[:i%3]
        yield dict(id=case['id'], turns=list(case['turns']), ideal=case['ideal'],
                   fixed=case['fixed'], order=order, solvers=['distilled','both'][::1-2*(i%2)])


def build(work, split):
    work.mkdir(mode=0o700)
    for src, name in [('quality/review27/client.py', 'transport.py'),
                      ('quality/clarify31/client.py', 'short.py'),
                      ('quality/clarify31/issues.py', 'issues.py'),
                      ('chat/clarification.py', 'clarification.py'),
                      ('quality/decomp45/run', 'run'),
                      ('jetson/tune/monitor.py', 'monitor.py'),
                      ('jetson/boost.sha256', 'boost.sha256')]:
        shutil.copyfile(src, work/name)
    for name in ('workflow.py','client.py'):
        shutil.copyfile(Path(__file__).with_name(name), work/name)
    (work/'jobs.json').write_text(json.dumps(list(jobs(split)), indent=2))
    (work/'inputs.sha256').write_text(''.join(
        f'{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n' for p in sorted(work.iterdir())))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('work', type=Path)
    parser.add_argument('split', choices=['smoke','dev','confirm'])
    args = parser.parse_args()
    build(args.work, args.split)
