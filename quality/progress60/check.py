"""Independent process restarts with two disposable checkouts and a loopback counter."""
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import secrets
import signal
import subprocess
import sys
import tempfile
import threading

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'chat'))
import editor
from test_request_usage import Provider

SOURCE = 'release = "LOT-stone-63"\n'
TASK = dict(goal='Check the parcel format.', rules=['Keep “LOT-” verbatim.'],
            verified='Checked the parser.', blockers='Missing integration test.',
            next_step='Check the caller.', pending=False,
            completed=['Inspect parser'], dependencies=['Check parser before caller'],
            sources=[dict(path='labels.py', symbol='release')],
            failures=[dict(approach='Empty value', failure='Invalid prefix',
                           retry_if='Prefix becomes optional')],
            actions=[dict(step='Inspect parser', status='done', check='Format matches',
                          recovery='First reviewed checkpoint')])

# End only the test child. The Python audit event precedes the actual rename.
# Check the replacement bytes so an unrelated rename cannot pass the test.
INTERRUPT = """
import os, runpy, signal, sys
def stop(event, args):
    if event == 'os.rename':
        with os.fdopen(os.open(args[0], os.O_RDONLY, dir_fd=args[2]), 'rb') as temp:
            if b'UNPUBLISHED' in temp.read():
                os.kill(os.getpid(), signal.SIGKILL)
sys.addaudithook(stop)
runpy.run_module('chat.progress', run_name='__main__')
"""


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def preview(record, env):
    with ThreadingHTTPServer(('127.0.0.1', 0), Provider) as model:
        model.capacity, model.count = 32768, lambda _: 900
        model.measured, model.requests = [], []
        threading.Thread(target=model.serve_forever, daemon=True).start()
        try:
            key = secrets.token_urlsafe(24)
            with editor.serve(key, model_port=model.server_port, idle=False) as api:
                result = subprocess.run([sys.executable, '-B', '-m', 'chat.handoff',
                                         '--port', str(api.server_port)],
                                        env=dict(env, GA1A_KEY=key), cwd=ROOT, timeout=10,
                                        text=True, input=json.dumps(record), capture_output=True)
                require(result.returncode == 0 and len(model.measured) == 1 and not model.requests,
                        'Expected one count and no generation')
                return result.stdout
        finally:
            model.shutdown()


def trial(root):
    project, other, home = root/'project', root/'other', root/'home'
    home.mkdir(mode=0o700)
    env = dict(HOME=str(home), PATH=os.environ['PATH'], GIT_CONFIG_NOSYSTEM='1',
               GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT='0', LANG='en_US.UTF-8')

    def git(*args):
        return subprocess.run(['git', '-c', 'user.name=Fixture', '-c',
                               'user.email=fixture@example.org', *args],
                              cwd=root, env=env, timeout=10, capture_output=True,
                              check=True, text=True).stdout.strip()

    def run(command, record=None, *, folder=project, generation=None, crash=False, denied=False):
        args = ['-c', INTERRUPT] if crash else ['-m', 'chat.progress']
        args.extend([command, 'parcel', '--project', str(folder)])
        if generation is not None:
            args.extend(['--replace', str(generation)])
        result = subprocess.run([sys.executable, '-B', *args], cwd=ROOT, timeout=15, env=env,
                                input=json.dumps(record) if record else '', capture_output=True,
                                text=True)
        if crash:
            require(result.returncode == -signal.SIGKILL, 'Writer did not stop at replacement')
        elif denied:
            require(result.returncode > 0 and not result.stdout and
                    TASK['goal'] not in result.stderr and 'Traceback' not in result.stderr,
                    f'{command} did not fail cleanly')
        else:
            require(result.returncode == 0, f'{command} failed')
            return json.loads(result.stdout) if result.stdout else None

    git('init', '-q', 'project')
    source = project/'labels.py'
    source.write_text(SOURCE)
    git('-C', 'project', 'add', 'labels.py')
    git('-C', 'project', 'commit', '-qm', 'Synthetic label')
    git('clone', '-q', '--no-hardlinks', 'project', 'other')
    head = git('-C', 'project', 'rev-parse', 'HEAD')
    require(git('-C', 'other', 'rev-parse', 'HEAD') == head, 'Control revisions differ')

    run('save', TASK)
    saved = run('resume')
    require(saved['generation'] == 1 and saved['revision'] == head, 'Unexpected checkpoint')
    require(all(saved['task'][k] == v for k, v in TASK.items() if k != 'pending'),
            'Incomplete task after restart')
    run('save', dict(TASK, next_step='UNPUBLISHED'), generation=1, crash=True)
    require(run('resume') == saved, 'Interrupted save changed the checkpoint')
    run('resume', folder=other, denied=True)
    run('show', folder=other, denied=True)

    evidence = dict(pending=False, current={'labels.py': SOURCE})
    run('handoff', dict(evidence, pending=True), denied=True)
    run('handoff', dict(evidence, current={'labels.py': 'stale'}), denied=True)
    record = run('handoff', evidence)
    text = preview(record, env)
    require(all(s in text for s in (TASK['goal'], *TASK['rules'], TASK['next_step'], SOURCE)),
            'Handoff lost a required field')
    require('UNPUBLISHED' not in text and 'Invalid prefix' not in text, 'Unrelated evidence')
    require(not git('-C', 'project', 'status', '--porcelain'), 'Client changed the checkout')

    git('-C', 'project', 'commit', '-qm', 'Revision only', '--allow-empty')
    run('resume', denied=True)
    run('save', TASK, generation=1)
    require(run('resume')['generation'] == 2, 'Reviewed update not saved')
    run('save', TASK, generation=1, denied=True)
    source.write_text('release = "LOT-coal"\n')
    run('resume', denied=True)
    run('handoff', evidence, denied=True)
    require(source.read_text() == 'release = "LOT-coal"\n', 'Overwrote a user edit')

    store = home/'.local/share/qwen4/progress'
    require(store.is_dir(), 'Missing private store')
    for path in (store, *store.rglob('*')):
        require(not path.is_symlink() and not path.stat().st_mode & 0o077, 'Non-private state')
        if path.is_file():
            require(b'LOT-stone-63' not in path.read_bytes(), 'Stored source text')
    run('forget', generation=2)
    run('show', denied=True)
    require(not any(TASK['goal'].encode() in p.read_bytes() for p in store.rglob('*') if p.is_file()),
            'Cleanup left task data behind')
    return dict(clean_restart=True, interrupted_restart=True, handoff=True,
                rejected=['other checkout', 'pending approval', 'stale excerpt',
                          'revision only', 'stale writer', 'working tree edit'],
                private_storage=True, cleanup=True)


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as directory:
        print(json.dumps(trial(Path(directory).resolve()), indent=2))
