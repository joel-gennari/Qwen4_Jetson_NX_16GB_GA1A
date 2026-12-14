"""Serial, guarded, prompt-only runs. State stays in a private per-batch folder."""
import json
from pathlib import Path
import re
import subprocess
import time

from quality.adaptive47.prepare import stage
from quality.design48.bench import checked


def ssh(command):
    return subprocess.check_output(['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=10',
                                    'jetson', 'cd ~/qwen4 && ' + command], text=True, timeout=90).strip()


def prepare(root, tasks, budget=512):
    if not tasks or len({t['id'] for t in tasks}) != len(tasks):
        raise ValueError('Empty or duplicate tasks')
    jobs = [dict(id=t['id'], requests=[['trial', t['prompt'], budget]]) for t in tasks]
    if not root.exists():
        stage(root, jobs)
    if json.loads((root/'jobs.json').read_text()) != jobs:
        raise ValueError('Batch settings changed')
    return jobs


def remote_path(root):
    name = (root/'remote').read_text().strip()
    if not re.fullmatch(r'loop51-[A-Za-z0-9]{10}', name):
        raise ValueError('Unexpected remote name')
    return name


def launch(root):
    if (root/'remote').exists():
        return remote_path(root)
    name = ssh('umask 077 && mktemp -d loop51-XXXXXXXXXX')
    with (root/'remote').open('x') as f:
        f.write(name)
    name = remote_path(root)
    files = [p for p in root.iterdir() if p.name != 'remote']
    subprocess.run(['scp', '-q', *files, f'jetson:qwen4/{name}/'], check=True, timeout=90)
    ssh(f'(nohup bash {name}/run >{name}/dispatch 2>&1 </dev/null & echo $! >{name}/pid)')
    return name


def collect(root):
    name = remote_path(root)
    while not (root/'exit').exists():
        state = ssh(f'cd {name} && if test -s exit; then cat exit; '
                    'elif test -s pid && kill -0 "$(cat pid)" 2>/dev/null; then echo running; '
                    'else echo incomplete; fi')
        if state != 'running':
            if state != '0':
                raise RuntimeError(f'Check guarded batch {name}, exit {state}')
            files = [f'jetson:qwen4/{name}/{f}' for f in
                     ('dispatch', 'guard.csv', 'rows.jsonl', 'answers.private', 'exit')]
            subprocess.run(['scp', '-q', *files, root], check=True, timeout=100)
            break
        time.sleep(15)
    if (root/'dispatch').read_text().count('"status":"ok"') != 2:
        raise RuntimeError('Check preflight and final health')


def run(root, tasks, budget=512):
    jobs = prepare(root, tasks, budget)
    launch(root)
    collect(root)
    guard, rows, outputs = checked(root, jobs)
    if any(row['stage'] != 'answer' or row['finish'] not in ('stop', 'length')
           or row['predicted_n'] > 3072 for row in rows):
        raise ValueError('Unexpected completion')
    return guard, rows, outputs
