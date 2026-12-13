"""Build an isolated client bundle. Never send test cases or Codex answers."""
import hashlib
import json
from pathlib import Path
import shutil
import sys

from quality.public32.prepare import RULES
from .tasks import TASKS
from .workflow import usable, planning


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def inputs(tasks=TASKS):
    return {t['id']: RULES + t['prompt'] for t in tasks}


def build(work, jobs):
    work.mkdir(mode=0o700)
    for src, name in [('quality/review27/client.py', 'transport.py'),
                      ('quality/clarify31/client.py', 'short.py'),
                      ('quality/clarify31/issues.py', 'issues.py'),
                      ('chat/clarification.py', 'clarification.py'),
                      ('jetson/tune/monitor.py', 'monitor.py'),
                      ('jetson/boost.sha256', 'boost.sha256')]:
        shutil.copyfile(src, work / name)
    for name in ('run', 'client.py', 'workflow.py'):
        shutil.copyfile(Path(__file__).with_name(name), work / name)
    (work/'jobs.json').write_text(json.dumps(jobs, indent=2))
    manifest = ''.join(f'{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n'
                       for p in sorted(work.iterdir()))
    (work/'inputs.sha256').write_text(manifest)


if __name__ == '__main__':
    work = Path(sys.argv[1])
    if not work.exists():
        work.mkdir(mode=0o700)
        for arm, task in [('D', planning), ('E', str)]:
            (work/f'{arm}.json').write_text(json.dumps({k:task(v) for k,v in inputs().items()},indent=2))
    else:
        plans = json.loads((work/'plans.private').read_text())
        if plans.keys() != inputs().keys() or not all(usable(p,'stop') for p in plans.values()):
            raise ValueError('Missing or invalid plan')
        build(work/'first', [dict(id=k, problem=v, external=plans[k]) for k,v in inputs().items()])
