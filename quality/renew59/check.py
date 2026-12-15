"""Run the Round 59 disposable read sequence through a loopback editor bridge."""
from collections import Counter
from dataclasses import replace
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import secrets
import sys
import tempfile
import threading

from chat import renewal

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'chat'))
import editor
from test_request_usage import Provider


TASK = renewal.Task('Inspect the release label. Keep the prefix “GA-”.',
                    ('Preserve case.', 'Use only the current label.'),
                    'Input schema checked.', 'Release still blocked.', 'Report the label.')
LABEL = 'label.txt'
OLD, NEW = 'winter-OLD', 'spring-NEW'


def require(condition, reason):
    if not condition:
        raise AssertionError(reason)


def send(api, key, body, expected):
    conn = HTTPConnection('127.0.0.1', api.server_port, timeout=5)
    try:
        conn.request('POST', editor.BASE+'/chat/completions', json.dumps(body),
                     {'Authorization': 'Bearer '+key, 'Content-Type': 'application/json'})
        response = conn.getresponse()
        require(response.status == expected, f'Unexpected completion status {response.status}')
        response.read()
    finally:
        conn.close()


def replay(project, api, key, model):
    counter = renewal.bridge_counter(key, api.server_port)
    (project / LABEL).write_text(OLD)
    full = [renewal.Read(LABEL, OLD)]
    active = tuple(full)
    actions = Counter()
    renewed = []
    stopped = None
    control_input = None
    for step in range(1, 26):
        # Duplicate one already-approved read during each of the first two windows.
        name = f'check-{step-1 if step in (7, 16) else step}.txt'
        if step == 13:
            (project / LABEL).write_text(NEW)
        path = project / name
        if not path.exists():
            path.write_text(name.ljust(3100, '.'))
        read = renewal.Read(name, path.read_text())
        full.append(read)
        task = replace(TASK, sources=(LABEL, name))
        if stopped is None:
            control = renewal._body(task, full, 'qwen4')
            measured = counter(control)
            if not measured['fits']:
                stopped = step
                control_input = measured['input_tokens']
                before = len(model.requests)
                send(api, key, control, 413)
                require(before == len(model.requests), 'Control generated despite overflow')
            else:
                send(api, key, control, 200)

        proposal = renewal.plan(task, (*active, read), pending=False, measure=counter,
                                reload=lambda path: (project / path).read_text())
        actions[proposal.action] += 1
        if proposal.action == 'renew':
            renewed.append(step)
        require(proposal.budget['fits'], 'Candidate overflowed')
        send(api, key, proposal.body, 200)
        answer = model.requests[-1]
        require(answer['max_tokens'] == 3072, 'Expected answer generation')
        require(model.count(answer) == proposal.budget['input_tokens'], 'Count drift')
        text = '\n'.join(map(editor.text, answer['messages']))
        expected = (task.goal, *task.rules, task.verified, task.blockers, task.next_step,
                    NEW if step >= 13 else OLD, read.content)
        require(all(value in text for value in expected), 'Lost a required field')
        require(step < 13 or OLD not in text, 'Stale evidence reached the model')
        active = proposal.reads

    require(stopped and len(renewed) >= 2, 'Insufficient pressure')
    require(set(actions) == {'continue', 'compact', 'prepare', 'renew'}, 'Skipped a threshold')
    require(len(full) == 26 and full[0].content == OLD, 'Original history changed')
    return dict(provider='scripted loopback', metric='answer request admission',
                steps=step, actions=dict(actions), renewals=renewed,
                control_413_step=stopped, control_input=control_input,
                final_input=proposal.budget['input_tokens'], current_label=True,
                verbatim_rules=True, context_window=model.capacity, output_reserved=3072)


def check():
    with tempfile.TemporaryDirectory() as root, ThreadingHTTPServer(('127.0.0.1', 0), Provider) as model:
        model.capacity = 32768
        model.count = lambda body: 32 + sum(4 + len(editor.text(m)) for m in body['messages'])
        model.measured, model.requests = [], []
        model.stops, model.metrics = {}, {}
        model.replies = {768: 'Task: Check\nPlan: Inspect\nAsk: NONE', 3072: 'Checked.'}
        threading.Thread(target=model.serve_forever, daemon=True).start()
        try:
            key = secrets.token_urlsafe(24)
            with editor.serve(key, model_port=model.server_port, idle=False) as api:
                return replay(Path(root), api, key, model)
        finally:
            model.shutdown()


if __name__ == '__main__':
    print(json.dumps(check(), indent=2))
