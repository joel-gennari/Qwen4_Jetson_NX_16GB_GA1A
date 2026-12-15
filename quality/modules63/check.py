"""Run a supervised refactor on a disposable Git project. Only fixture code is executed."""
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile
import threading

from chat.handoff import cline_line, prepare
from chat.renewal import bridge_counter
from quality.cline55.check import require, sandbox
from quality.renew59.check import Provider, editor, send

ROOT = Path(__file__).resolve().parents[2]
GOAL = 'Extract parcel helpers and migrate the booking caller.'
RULE = 'Keep the "BX-" prefix and all leading zeroes.'
WEIGHTS = 'def charge(grams):\n    return (grams + 4) // 5\n'
MIGRATED = 'def units(grams):\n    return -(-grams // 5)\n\ncharge = units\n'
LABELS = 'def name(code):\n    return "BX-" + code\n'
BROKEN = 'def name(code):\n    return "BX-" + str(int(code))\n'
FIXED = 'def name(code):\n    return "BX-{}".format(code)\n'
BOOKING = ('from weights import charge\nfrom labels import name\n\n'
           'def ticket(code, parts):\n    return name(code), charge(sum(parts))\n')
CALLER = BOOKING.replace('charge', 'units')
FILES = {'labels.py': LABELS, 'weights.py': WEIGHTS, 'booking.py': BOOKING}
CHECKS = {
    'existing': 'from booking import ticket; assert ticket("007", [4, 2]) == ("BX-007", 2)',
    'label': 'from labels import name; assert name("47") == "BX-47"',
    'weight': 'from weights import units, charge; assert units(5) == charge(5) == 1 and units(6) == 2',
    'booking': 'from booking import ticket; assert ticket("8", [3, 2]) == ("BX-8", 1)',
    'empty': 'from booking import ticket; assert ticket("0", []) == ("BX-0", 0)',
}


def stage(name, work, files, needs=()):
    return dict(id=name, work=work, workflow='Read and compare callers', files=files,
                needs=list(needs), checks=[name])


PLAN = dict(baseline=['existing'], results={}, integration=['existing', 'empty'], steps=[
    stage('weight', 'Extract the weight calculation.', ['weights.py']),
    stage('label', 'Isolate the parcel label.', ['labels.py']),
    stage('booking', 'Migrate the booking caller.', ['weights.py', 'booking.py'], ['weight', 'label']),
])
TASK = dict(goal=GOAL, rules=[RULE], pending=False, plan=PLAN)


def exercise(root, api, model, key, cline):
    url = f'http://127.0.0.1:{api.server_port}'
    project = root/'project'
    if cline:
        run, project, config = sandbox(root, url, key)
        run('auth', '--config', str(config), '-p', 'openai', '-b', url + editor.BASE,
            '-k', key, '-m', 'qwen4')
    else:
        project.mkdir()
    home = root/'home'
    home.mkdir(mode=0o700)
    env = dict(PATH=os.environ['PATH'], HOME=str(home), GIT_CONFIG_NOSYSTEM='1',
               GIT_CONFIG_GLOBAL=os.devnull, LANG='en_US.UTF-8')
    files = FILES.copy()

    def edit(path, body):
        (project/path).write_text(body)
        files[path] = body

    for path, body in FILES.items():
        edit(path, body)
    for args in [('init', '-q'), ('add', '.'), ('commit', '-qm', 'Parcel')]:
        subprocess.run(['git', '-c', 'user.name=Test', '-c', 'user.email=test@example.org', *args],
                       cwd=project, check=True, env=env, timeout=10)

    generation = None

    def cli(action, data=None, *, name='parcel', deny=False, stale=False):
        nonlocal generation
        args = [sys.executable, '-B', '-m', 'chat.progress', action, name, '--project', str(project)]
        if action in ('record', 'refresh', 'forget'):
            args += ['--replace', str(generation-1 if stale else generation)]
        proc = subprocess.run(args, input=json.dumps(data), text=True, capture_output=True,
                              cwd=ROOT, env=env, timeout=15)
        if deny:
            require(proc.returncode == 2 and not proc.stdout and 'Traceback' not in proc.stderr,
                    f'{action} should fail cleanly')
            return
        require(proc.returncode == 0, f'{action} failed: '+proc.stderr[:300])
        out = json.loads(proc.stdout)
        if name == 'parcel' and action in ('save', 'record', 'refresh'):
            generation = out['generation']
            require(cli('resume')['state'] == out['state'], 'Restart changed readiness')
        return out

    def unchanged():
        require({p.name: p.read_text() for p in project.glob('*.py')} == files, 'Unexpected edit')

    def record(step, status, evidence, **kwargs):
        return cli('record', dict(step=step, pending=False, result=dict(status=status, evidence=evidence)),
                   **kwargs)

    def verify(step, *checks, fail=False):
        unchanged()
        evidence = {}
        for check in checks:
            # No task field, checkpoint string or model answer is passed to the interpreter.
            body = 'import sys; sys.path.insert(0, ".")\n'+CHECKS[check]
            p = subprocess.run([sys.executable, '-ISB', '-c', body], cwd=project, env=env,
                               capture_output=True, text=True, timeout=5)
            require(p.returncode == 0 or (fail and p.stderr.endswith('AssertionError\n')),
                    'Unexpected fixture failure')
            evidence[check] = 'Passed' if not p.returncode else 'Assertion failed'
        require(('Assertion failed' in evidence.values()) == fail, 'Wrong fixture outcome')
        return record(step, 'failed' if fail else 'passed', evidence)['state']

    def refresh(*invalid):
        cli('resume', deny=True)
        review = cli('review')
        require(review['invalidated'] == sorted(invalid) and not review['reset'], 'Invalidation drift')
        return cli('refresh', dict(reviewed=review['reviewed'], pending=False))['state']

    def handoff(step, paths, omitted):
        current = {name: files[name] for name in paths}
        task = cli('handoff', dict(step=step, pending=False, current=current))
        opening = prepare(json.dumps(task), bridge_counter(key, api.server_port))
        required = [GOAL, RULE, task['next_step'], *current.values()]

        def trace():
            messages = model.requests[-1]['messages']
            received = '\n'.join(editor.text(m) for m in messages if m['role'] == 'user')
            require(all(item in received for item in required), 'Goal, rule, check or source lost')
            require(all(item not in received for item in omitted), 'Unrelated or obsolete evidence')

        model.requests.clear()
        send(api, key, dict(model='qwen4', messages=[dict(role='user', content=opening)]), 200)
        trace()
        if cline:
            model.requests.clear()
            events = run('--config', str(config), '--act', '--timeout', '35', '--json', cline_line(opening))
            require(any(json.loads(line).get('text', '').strip() == 'PLAN_OK'
                        for line in events.splitlines() if line.startswith('{')), 'Cline completion')
            require([r['max_tokens'] for r in model.requests] == [768, 3072], 'Cline request drift')
            trace()
        unchanged()

    # Free-text dependencies leave ordering to the operator.
    manual = dict(goal=GOAL, rules=[RULE], pending=False, verified='Baseline checked.',
                  blockers='Weight blocked.', next_step='Inspect booking.',
                  dependencies=['Booking waits for weight.'],
                  sources=[dict(path='booking.py', symbol='ticket')])
    cli('save', manual, name='manual')
    request = dict(pending=False, current={'booking.py': BOOKING})
    require(cli('handoff', request, name='manual')['current'] == request['current'], 'Control drift')
    require(cli('save', TASK)['state']['ready'] == ['baseline'], 'Skipped baseline')
    verify('baseline', 'existing')
    cli('handoff', dict(step='weight', pending=False, current={}), deny=True)
    blocked = record('weight', 'blocked', {'weight': 'Read denied.'})['state']
    require(blocked['ready'] == ['label'] and blocked['blocked'] == ['weight'], 'Blocked branch')
    cli('handoff', dict(request, step='booking', current={'booking.py': BOOKING, 'weights.py': WEIGHTS}),
        deny=True)
    record('booking', 'passed', {'booking': 'Premature'}, deny=True)
    handoff('label', ['labels.py'], [WEIGHTS, BOOKING])
    edit('labels.py', BROKEN)
    refresh()
    verify('label', 'label')
    # Explicit approval arrives later. No automatic read or action replay.
    cli('record', dict(step='weight', pending=False, result=None))
    edit('weights.py', MIGRATED)
    cli('handoff', dict(step='weight', pending=False, current={'weights.py': WEIGHTS}), deny=True)
    refresh()
    verify('weight', 'weight')
    handoff('booking', ['weights.py', 'booking.py'], [WEIGHTS, BROKEN, LABELS])
    edit('booking.py', CALLER)
    refresh()
    record('booking', 'passed', {'booking': 'Obsolete'}, stale=True, deny=True)
    ready = verify('booking', 'booking')
    require(ready['ready'] == ['integration'] and not ready['complete'], 'Premature completion')
    record('integration', 'passed', {'empty': 'Passed'}, deny=True)
    failed = verify('integration', 'existing', 'empty', fail=True)
    require(failed['blocked'] == ['integration'] and not failed['complete'], 'Regression missed')
    edit('labels.py', FIXED)
    refreshed = refresh('label', 'booking', 'integration')
    require(refreshed['ready'] == ['label'], 'Wrong repair focus')
    verify('label', 'label')
    verify('booking', 'booking')
    require(verify('integration', 'existing', 'empty')['complete'], 'Project still incomplete')
    if cline:
        require(len(list((config/'data/tasks').iterdir())) == 2, 'Cline did not start two tasks')
    unchanged()
    cli('forget')
    return dict(provider='scripted loopback', context=32768, manual_handoff_admitted=True,
                baseline_required=True, denied_read_blocked=True, downstream_refused=True,
                independent_pass=True, refreshed_after_edit=True, stale_writer_refused=True,
                api_handoffs=2, cline_handoffs=2 if cline else 0, scoped_evidence=True,
                checkpoint_restarts=generation, complete_after_module_checks=False,
                failed_integration_blocked=True, invalidated=['booking', 'integration', 'label'],
                complete_after_recheck=True)


def check(cline=False):
    with tempfile.TemporaryDirectory(dir='/private/tmp' if cline else None) as tmp, \
            ThreadingHTTPServer(('127.0.0.1', 0), Provider) as model:
        model.requests, model.measured, model.metrics, model.stops = [], [], {}, {}
        model.capacity, model.count = 32768, lambda body: 12000
        model.replies = {768: 'Task: Review\nPlan: Check\nAsk: NONE',
                         3072: '<attempt_completion><result>PLAN_OK</result></attempt_completion>'}
        threading.Thread(target=model.serve_forever, daemon=True).start()
        try:
            key = secrets.token_urlsafe(24)
            with editor.serve(key, model_port=model.server_port, idle=False) as api:
                return exercise(Path(tmp).resolve(), api, model, key, cline)
        finally:
            model.shutdown()


if __name__ == '__main__':
    print(json.dumps(check('--cline' in sys.argv), indent=2))
