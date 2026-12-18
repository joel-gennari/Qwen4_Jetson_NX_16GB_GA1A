"""Render the unmodified workstation project prompt on isolated synthetic files."""
from contextlib import contextmanager
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sys
import tempfile

from ga1a_os import ista_harness, ista_session, project, workspace
from jetson.ista132 import probe

TARGETS = ('first.py', 'second.py')
FILES = TARGETS + ('caller.py',)
PENALTY = {'current': 1.5, 'repair': 0.0}


@contextmanager
def fixture(job):
    if tuple(job['files']) != FILES:
        raise ValueError('Unexpected synthetic file names')
    with tempfile.TemporaryDirectory() as folder:
        for name, source in job['files'].items():
            (Path(folder)/name).write_text(source)
        yield workspace.Workspace(folder)


def render(ws, job, name):
    question = (f'Fix {name} only. Review first.py, second.py and caller.py. '
                'The other module will be fixed separately to the same specification. '
                'Keep caller.py unchanged.\n' + job['prompt'])
    parts = project.gather(ws, ws.files(), question)
    if (not project.wants_edit(question) or len(question.encode()) > 4096
            or {p.file.name:p.text for p in parts} != job['files']):
        raise ValueError('Missing or truncated source')
    guide = ista_harness.ista_guidance(question)
    prefix = guide+'\n\n' if guide else ''
    return prefix+project.prompt_for(question, parts, [], True, files_first=True), parts


def requests(jobs):
    for i, job in enumerate(jobs):
        with fixture(job) as ws:
            for arm in (list(PENALTY) if i%2 == 0 else list(reversed(PENALTY))):
                for name in TARGETS:
                    prompt, _ = render(ws, job, name)
                    yield dict(name=job['name'], target=name, arm=arm, penalty=PENALTY[arm],
                               prompt=prompt, prompt_sha256=sha256(prompt.encode()).hexdigest())


def reference(jobs):
    return [dict(row, arm='iq1') for row in requests(jobs) if row['arm']=='current']


def coordinated(jobs):
    for job in jobs:
        with fixture(job) as ws:
            question = 'Fix first.py and second.py together. Review caller.py.\n' + job['prompt']
            parts = project.gather(ws, ws.files(), question)
            if {p.file.name:p.text for p in parts} != job['files']:
                raise ValueError('Incomplete project')
            prompt = project.prompt_for(question,parts,[],True,files_first=True)
            single = 'Propose exactly one edit to an existing file.'
            both = ('Propose exactly two edits, first to first.py and then to second.py. '
                    'Write two consecutive EDIT blocks in that order, one per file. '
                    'Start the second EDIT on the next line after the first >>>>>>> REPLACE.')
            if prompt.count(single) != 1:
                raise ValueError('Review project prompt')
            guide = ista_harness.ista_guidance(question)
            prompt = (guide+'\n\n' if guide else '')+prompt.replace(single,both)
            yield dict(name=job['name'], target='both', arm='joint', penalty=PENALTY['repair'],
                       prompt=prompt, prompt_sha256=sha256(prompt.encode()).hexdigest())


JOINT = ('joint','complete','functions')


def joint_requests(jobs):
    read = ('If more information is essential, reply with just READ relative/path, '
            'READ relative/path:line or SEARCH exact_symbol. Otherwise follow this task contract.')
    complete = ('All three files are included in full. No further reads or searches are needed. '
                'Return the requested edits directly.')
    for i,row in enumerate(coordinated(jobs)):
        if row['prompt'].count(read) != 1:
            raise ValueError('Review file access prompt')
        prompt = row['prompt'].replace(read,complete)
        other = dict(row,arm='complete',prompt=prompt,prompt_sha256=sha256(prompt.encode()).hexdigest())
        yield from ((row,other) if i%2==0 else (other,row))
        start = prompt.index('Propose exactly two edits,')
        end = prompt.index('>>>>>>> REPLACE\nPrevious conversation', start)+len('>>>>>>> REPLACE')
        rule = ('Return only two complete Python function definitions in one Python code block. '
                'Put the function for first.py first, then the function for second.py. '
                'Keep their exact signatures. Include no other statements or prose.')
        functions = prompt[:start]+rule+prompt[end:]
        yield dict(row,arm='functions',prompt=functions,prompt_sha256=sha256(functions.encode()).hexdigest())


def confirmation(arm):
    from quality.ista135 import tasks
    if arm not in JOINT:
        raise ValueError('No qualifying method')
    return [r for r in joint_requests(tasks(held=True)) if r['arm'] == arm]


def build(out, *, iq1=False, joint=False, confirm=False):
    from quality.ista135 import tasks
    if joint and (iq1 or confirm):
        raise ValueError('Separate profiles only')
    if confirm:
        from jetson.ista135.report import development
        rows = confirmation(development()['selected'])
        expected = 4
    else:
        renderer, expected = (reference,12) if iq1 else (joint_requests,18) if joint else (requests,24)
        rows = list(renderer(tasks()))
    if len(rows) != expected:
        raise ValueError('Incomplete bank')
    out.mkdir(mode=0o700)
    for source, name in [(ista_session.__file__, 'peer.py'), (probe.__file__, 'probe.py'),
                         (Path(__file__).parents[1]/'ista133/trial.py', 'trial.py'),
                         (Path(__file__).with_name('reference.py' if iq1 else 'study.py'), 'study.py')]:
        shutil.copyfile(source, out/name)
    (out/'requests.json').write_text(json.dumps(rows))
    (out/'run').write_text('''#!/bin/bash
set -eu
umask 077
dir=$(cd "$(dirname "$0")" && pwd)
trap 'echo "$?" > "$dir/exit"' EXIT
cd "$HOME/.local/share/ga1a-os/current"
python3 -EsBu -c 'import sys, runpy; sys.path.append(sys.argv[1]); runpy.run_module("study", run_name="__main__")' "$dir"
''')


if __name__ == '__main__':
    if sys.argv[2:] not in ([], ['--iq1'], ['--joint'], ['--confirm'], ['--confirm','--iq1']):
        raise ValueError('Expected a new directory and optional --iq1, --joint or --confirm')
    build(Path(sys.argv[1]), iq1='--iq1' in sys.argv, joint='--joint' in sys.argv,
          confirm='--confirm' in sys.argv)
