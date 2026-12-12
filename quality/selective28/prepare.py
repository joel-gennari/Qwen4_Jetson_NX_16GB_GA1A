"""Assemble a private isolated job on the Mac."""
import json
from pathlib import Path
import shutil
import sys

from quality.direct25.cases import fresh
from quality.direct25.prepare import history
from quality.selective28.sweep import TASKS


def prepare(root, dest):
    dest.mkdir(mode=0o700)
    jobs = dict(history(root))
    jobs.update((name, data) for name, data in fresh() if data.get('reasoning_budget_tokens') == 512)
    (dest/'requests.json').write_text(json.dumps([(name, jobs[name]) for name in TASKS])+'\n')
    for src, name in [('switch24/build.py', 'base.py'), ('direct25/client.py', 'client.py'),
                      ('selective28/build.py', 'build.py'), ('selective28/sweep.py', 'sweep.py')]:
        shutil.copyfile(Path('quality')/src, dest/name)
    run = Path('quality/switch24/run').read_text()
    run = run.replace('    started=$SECONDS', '    python3 -B "$d/build.py" >"$out/library.sha256"\n    started=$SECONDS')
    run = run.replace('"$d/client.py" lab', '"$d/sweep.py"')
    if 'library.sha256' not in run or 'sweep.py' not in run:
        raise ValueError('Changed runner')
    (dest/'run').write_text(run)


if __name__ == '__main__':
    prepare(Path(sys.argv[1]), Path(sys.argv[2]))
