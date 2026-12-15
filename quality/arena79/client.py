"""Run from a private Jetson bundle. Do not execute model-authored code."""
import json
from pathlib import Path
import subprocess
import sys
import time

from ga1a_worker import provider, reading
from task import plan, scaffold


def run(root):
    state, project = root/'state', root/'project'
    scaffold(project)
    spec = plan()

    def cli(*args, data=None):
        result = subprocess.run([sys.executable, '-B', '-m', 'ga1a_worker', '--state', state, *args],
                                cwd=root, capture_output=True, input=json.dumps(data), text=True,
                                timeout=520, check=True)
        if result.stdout:
            return json.loads(result.stdout)

    key = cli('submit', '--workspace', project, '--allow-read', '--allow-edits', data=spec)['id']
    started = time.monotonic()
    model = provider.LocalModel()
    for _ in range(spec['max_attempts']+1):
        status = cli('status', key)
        if status['status'] not in ('queued','running'):
            break
        done = status['done']
        candidates = [s['target'] for s in spec['steps'] if s['id'] in done]
        step = next((s for s in spec['steps'] if s['id'] not in done and s['id'] not in status['stops']
                     and set(s['needs']) <= set(done)), None)
        if step and step["reads"] != "dependencies":
            try:
                chosen, usage = reading.suggest(model, step['work'], candidates)
            except provider.InvalidReply:
                chosen, usage = None, {}
            print(json.dumps(dict(step=step['id'], chosen=chosen, expected=step['reads'],
                                  matches=chosen is not None and set(chosen)==set(step['reads']),
                                  selection=usage)), flush=True)
        cli('serve', '--once')
        current = cli('status', key)
        print(json.dumps(dict(done=current['done'], status=current['status'],
                              attempts=current['attempts'], failed=current['failed'])), flush=True)
        if current['attempts']==status['attempts'] and current['done']==done:
            break
    final = cli('status', key)
    print(json.dumps(dict(final={k:final[k] for k in ('status','attempts','done','failed','stops','usage')},
                          elapsed=round(time.monotonic()-started, 3))), flush=True)


if __name__ == '__main__':
    run(Path(__file__).resolve().parent)
