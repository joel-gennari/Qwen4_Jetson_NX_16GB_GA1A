"""Prepare a private driver from the unchanged paired Round 35 transport."""
from pathlib import Path
import shutil
import sys

BASE = Path('quality/stock35')
HERE = Path('quality/projects39')


def driver():
    code = (BASE/'client.py').read_text()
    # Same four modes, one original request per engine, 7/7/6 projects.
    for old, new in [
        ('TASKS[4*block:4*block+4]', 'TASKS[7*block:7*block+7]'),
        ("            if detail:\n                send('specified', payload(clarification.confirmed(text, detail)))\n", ''),
    ]:
        if code.count(old)!=1:
            raise ValueError('Unexpected Round 35 driver')
        code = code.replace(old,new)
    return code


def prepare(folder):
    folder.mkdir(mode=0o700)
    (folder/'client.py').write_text(driver())
    for path in (BASE/'run', BASE/'session', HERE/'tasks.py', Path('results/2026-12-13/lab-35/stock.sha256'),
                 Path('chat/early.py'), Path('chat/clarification.py'), Path('chat/answer_check.py'),
                 Path('snapshots/2026-12-12-boost/upstream'), Path('snapshots/2026-12-12-boost/weights.sha256')):
        shutil.copy(path,folder)


if __name__ == '__main__':
    prepare(Path(sys.argv[1]))
