"""Prepare an owner-only bundle for a reviewed Round 72 promotion on the pinned installation."""
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sys

from jetson.speed71.bundle import groups
from jetson.speed71.report import report

HERE = Path(__file__).resolve().parent
EVIDENCE = Path('results/2026-12-16/lab-72/comparison')


def validate(root):
    verdict = report(root)
    if not verdict['qualifies'] or verdict != json.loads((root/'summary.json').read_text()):
        raise ValueError('Review complete paired results before installation')
    pins = {arm:Path('jetson',filename).read_text().split()[0] for arm,filename in
            [('A','boost.sha256'),('B','boost72.sha256')]}
    markers = json.loads((root/'dispatch.json').read_text())
    order = 'ABBAAB'
    if markers != [dict(index=i,arm=arm,dispatch={'xs':4,'xxs':5,'s':4} if arm=='B' else {})
                   for i,arm in enumerate(order)]:
        raise ValueError('Unexpected GPU dispatch')
    if (root/'libraries.txt').read_text().splitlines() != [
            f'{i} {arm} verified {pins[arm]}' for i,arm in enumerate(order)]:
        raise ValueError('Recheck library digests')


def build(path):
    validate(EVIDENCE)
    path.mkdir(mode=0o700)
    for filename in ('qwen4','profile.boost72','boost.sha256','boost72.sha256','bench.py',
                     'round12/isolate','tune/monitor.py','speed71/activate','speed71/live72.py'):
        shutil.copyfile(Path('jetson',filename),path/Path(filename).name)
    shutil.copyfile('quality/review27/client.py',path/'transport.py')
    (path/'tasks.json').write_text(json.dumps(groups()))
    (path/'release.sha256').write_text(''.join(
        f'{sha256(f.read_bytes()).hexdigest()}  {f.name}\n' for f in sorted(path.iterdir())))


if __name__ == '__main__':
    build(Path(sys.argv[1]))
