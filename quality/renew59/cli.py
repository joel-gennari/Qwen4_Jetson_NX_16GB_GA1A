"""Trace two supervised handoffs through the installed Cline CLI and local bridge."""
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import secrets
import sys
import tempfile
import threading

from chat.renewal import Read, Task, bridge_counter, plan
from quality.cline55.check import digest, require, sandbox

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'chat'))
import editor
from test_request_usage import Provider


def exercise(root, api, key, model):
    url = f'http://127.0.0.1:{api.server_port}'
    run, project, config = sandbox(root, url, key)
    run('auth', '--config', str(config), '-p', 'openai', '-b', url + editor.BASE,
        '-k', key, '-m', 'qwen4')
    source = project / 'label.txt'
    values = ('SAND_51', 'MOSS_62', 'LILAC_73')
    goal = 'Check the shipping label.'
    rule = 'Keep the prefix "LOT-" and the original case.'
    task = Task(goal, (rule,), 'Label inspected.', 'None', 'Report the current label.')
    opening = goal + '\n' + rule
    for index, value in enumerate(values):
        source.write_text(value)
        before = digest(project)
        if index:
            # Simulate a full API window. The bridge separately measures the
            # new Cline envelope with its own system prompt and tool guidance.
            candidate = plan(task, [Read(source.name, values[index - 1])],
                             reload=lambda path: (project / path).read_text(),
                             measure=bridge_counter(key, api.server_port),
                             pending=False)
            require(candidate.action == 'renew', 'Expected a fresh context')
            opening = candidate.handoff
        else:
            opening += '\nCurrent label: ' + source.read_text()

        model.requests.clear()
        events = run('--config', str(config), '--act', '--timeout', '35', '--json', opening)
        require(before == digest(project), 'Cline changed the fixture')
        require(any(json.loads(line).get('text', '').strip() == 'END_LABEL'
                    for line in events.splitlines() if line.startswith('{')), 'Missing completion')
        require(sum(p.is_dir() for p in (config / 'data/tasks').iterdir()) == index + 1,
                'Expected a distinct Cline task')
        require([r['max_tokens'] for r in model.requests] == [768, 3072],
                'Expected planner and answer only')
        messages = model.requests[-1]['messages']
        received = '\n'.join(editor.text(m) for m in messages if m['role'] == 'user')
        require(all(item in received for item in (goal, rule, value)), 'Missing rule or source')
        require(all(old not in received for old in values[:index]), 'Obsolete evidence received')
    print('Three Cline tasks, two handoffs. Goal, rule and current label verified at each answer.')


def check():
    with tempfile.TemporaryDirectory(prefix='renew-', dir='/private/tmp') as root, \
            ThreadingHTTPServer(('127.0.0.1', 0), Provider) as model:
        model.requests, model.measured = [], []
        model.capacity = 32768
        model.count = lambda body: 28000 if sum(
            m['role'] == 'user' for m in body['messages']) > 1 else 12000
        model.stops, model.metrics = {}, {}
        model.replies = {768: 'Task: Check label\nPlan: Inspect\nAsk: NONE',
                         3072: '<attempt_completion><result>END_LABEL</result></attempt_completion>'}
        threading.Thread(target=model.serve_forever, daemon=True).start()
        try:
            key = secrets.token_urlsafe(24)
            with editor.serve(key, model_port=model.server_port, idle=False) as api:
                exercise(Path(root), api, key, model)
        finally:
            model.shutdown()


if __name__ == '__main__':
    check()
