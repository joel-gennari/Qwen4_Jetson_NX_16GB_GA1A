"""Only synthetic reviewed workstation inputs and pinned runtime helpers travel."""
from contextlib import contextmanager
from hashlib import sha256
import json
from pathlib import Path
import shlex
import shutil
import sys
import tempfile

from ga1a_os import ista_harness as ista, ista_session, project
from ga1a_os.workspace import Workspace, matching_line
from jetson.ista132 import probe
from quality.ista136 import tasks


@contextmanager
def fixture(job):
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        for name, source in job['files'].items():
            path = root/name
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_text(source)
        yield Workspace(root)


def render(ws, job, arm):
    targets = ista.requested_pair(job['prompt'])
    if targets != tuple(job['targets']):
        raise ValueError('Wrong routing')
    parts = ista.inputs(ws,targets,job['prompt'])
    if arm=='excerpt':
        for index,part in enumerate(parts):
            limit = 4000 if index else 7500
            line = matching_line(part.file,job['prompt']) if len(part.text.encode())>limit else 1
            parts[index] = project.excerpt(part.file,line,limit)
    if [p.file.name for p in parts] != [*targets,*job['context']]:
        raise ValueError('Unexpected file selection')
    partial = sum(p.file.text!=p.text for p in parts)
    if partial != int(arm=='excerpt'):
        raise ValueError('Unexpected clipped inputs')
    prompt = ista.pair_prompt(parts,job['prompt'],[],trace=arm=='trace')
    return parts,dict(name=job['name'],arm=arm,partial=partial,files=len(parts),
                      prompt=prompt,prompt_sha256=sha256(prompt.encode()).hexdigest())


def requests(held=False):
    for index,job in enumerate(tasks(held)):
        with fixture(job) as ws:
            order = ('full',) if held else ('excerpt','full') if index%2==0 else ('full','excerpt')
            for arm in order:
                yield render(ws,job,arm)[1]


def revision(jobs):
    for job in jobs:
        with fixture(job) as ws:
            yield render(ws,job,'trace')[1]


def stage_requests(stage):
    if stage=='workstation':
        return list(revision(tasks()[:1]))
    if stage=='trace':
        return list(revision(tasks()+tasks(True)))
    if stage=='fresh':
        from quality.ista136 import fresh
        return list(revision(fresh.tasks()))
    return list(requests(stage=='confirm'))


def build(out, stage):
    if stage not in ('screen','confirm','workstation','trace','fresh'):
        raise ValueError('Unknown stage')
    rows = stage_requests(stage)
    out.mkdir(mode=0o700)
    for source, name in [(ista_session.__file__, 'peer.py'), (probe.__file__, 'probe.py'),
                         (Path(__file__).parents[1]/'ista133/trial.py','trial.py'),
                         (Path(__file__).with_name('study.py'),'study.py')]:
        shutil.copyfile(source, out/name)
    if stage=='workstation':
        from ga1a_os import desktop
        from jetson.ista132 import workstation
        shutil.copyfile(workstation.__file__,out/'workstation.py')
        shutil.copyfile(Path(__file__).with_name('client.py'),out/'study.py')
        (out/'desktop.txt').write_text(shlex.split(desktop.peer_command())[-1])
    (out/'requests.json').write_text(json.dumps(rows))
    (out/'run').write_text('''#!/bin/bash
set -eu
umask 077
dir=$(cd "$(dirname "$0")" && pwd)
trap 'echo "$?" > "$dir/exit"' EXIT
cd "$HOME/.local/share/ga1a-os/current"
python3 -EsBu -c 'import sys, runpy; sys.path.append(sys.argv[1]); runpy.run_module("study", run_name="__main__")' "$dir"
''')


if __name__=='__main__':
    build(Path(sys.argv[1]),sys.argv[2])
