"""Build an isolated replay from the existing stock comparison and coding suite."""
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sys

from quality.stock35.tasks import TASKS
from jetson.round16.trial16 import requests

BASE = Path('quality/stock35')
HERE = Path(__file__).parent


def blocks():
    groups = []
    for block, index in enumerate((1, 2, 5)):
        rows = [(name, prompt, limit, 'long')
                for (name, prompt, limit, _), _ref in requests(index, False, True)
                if limit == 1536]
        rows.extend((name, prompt, limit, 'edit')
                    for (name, prompt, limit, _), ref in requests(index, False, True) if ref)
        rows.extend((name, prompt, 3072, 'short')
                    for name, prompt, _ in TASKS[4*block+2:4*block+4])
        groups.append(rows)
    return groups


def build(out):
    out.mkdir(mode=0o700)
    for src in (BASE/'client.py', BASE/'tasks.py', HERE/'measure.py',
                Path('chat/answer_check.py'), Path('chat/early.py'), Path('chat/clarification.py'),
                Path('results/2026-12-13/lab-35/stock.sha256'),
                Path('snapshots/2026-12-12-boost/weights.sha256'),
                Path('snapshots/2026-12-12-boost/upstream')):
        shutil.copyfile(src, out/src.name)
    (out/'jobs.json').write_text(json.dumps(blocks()))
    # Keep the existing lock, restoration, library checks and monitor.
    for name in ('run', 'session'):
        text = (BASE/name).read_text()
        for old, new in [('profile.boost', 'profile.boost72'), ('boost.sha256', 'boost72.sha256'),
                         ('group15/full', 'down72/full'), ('client.py', 'measure.py'),
                         ('boost:0 stock:01 boost:12 stock:2', 'stock:0 boost:0 boost:1 stock:1 stock:2 boost:2')]:
            text = text.replace(old, new)
        (out/name).write_text(text)
    inputs = [(p, out.name+'/'+p.name) for p in sorted(out.iterdir())]
    inputs.extend((Path('jetson')/p, p) for p in
                  ('qwen4', 'serve', 'tune/monitor.py', 'boost72.sha256', 'profile.boost72'))
    (out/'manifest').write_text(''.join(f'{sha256(p.read_bytes()).hexdigest()}  {name}\n'
                                        for p, name in inputs))


if __name__ == '__main__':
    build(Path(sys.argv[1]))
