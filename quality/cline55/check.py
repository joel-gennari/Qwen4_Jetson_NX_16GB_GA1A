"""Disposable Cline 2.14.0 conversation test. The only provider is a scripted peer."""
from copy import deepcopy
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import secrets
import shutil
import signal
import subprocess
import tempfile
import threading

from quality.client54.mock import completion
from quality.clients53.claude import PROFILE, endpoint

FILES = {
    'labels.txt': 'group=BLUEBIRD_32\n' + 'local label entry\n' * 240,
    'defaults.txt': 'format=KIT_615\n',
}
QUESTIONS = (
    'Read labels.txt then defaults.txt once each. Return the group. Do not edit or run commands.',
    'Side question: In this list what is the final tag? ' + 'green ' * 740 + 'MARBLE_97',
    'Explain that again.',
    'Back to the main task: What is the format from the earlier files?',
    'Back to the side question: What was the final tag?',
    'Back to the main task: Has the source changed?',
)
# Distinct values for tracing whether the previous *answer* appears versus just the request.
ANSWERS = ('BLUEBIRD_32 FIRST_OK', 'MARBLE_97 SECOND_OK', 'MARBLE_97 THIRD_OK',
           'KIT_615 FOURTH_OK', 'MARBLE_97 FIFTH_OK', 'CHECK_SOURCE SIXTH_OK')
READS = tuple(f'<read_file><path>{name}</path></read_file>' for name in FILES)
REPLIES = READS + tuple(f'<attempt_completion><result>{answer}</result></attempt_completion>'
                        for answer in ANSWERS)


def require(condition, failure):
    if not condition:
        raise RuntimeError(failure)


class Peer(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        state = self.server
        size = int(self.headers.get('Content-Length', 0))
        if (self.headers.get('Authorization') != 'Bearer ' + state.key or
                self.path != '/v1/chat/completions' or not 0 < size <= 1024**2):
            return self.send_error(400)
        body = json.loads(self.rfile.read(size))
        with state.lock:
            pos = len(state.calls)
            if (pos >= len(REPLIES) or body.get('model') != 'qwen4-off' or
                    body.get('stream') is not True or body.get('tools')):
                return self.send_error(400)
            state.calls.append(body['messages'])
            completion(self, REPLIES[pos])


def sandbox(root, url, key):
    """Same restricted macOS profile as Round 54, reused across CLI restarts."""
    cli = Path(shutil.which('cline') or '').resolve()
    node = Path(shutil.which('node') or '').resolve()
    require(cli.name == 'cli.mjs' and cli.parent.parent.name == 'cline' and node.name == 'node',
            'Requires npm Cline and Node')
    state, project = root/'state', root/'project'
    state.mkdir()
    project.mkdir()
    config = state/'config'
    profile = root/'client.sb'
    profile.write_text(PROFILE.replace('PORT', endpoint(url)))
    cmd = ['/usr/bin/sandbox-exec', '-D', f'CLI={cli.parent.parent}', '-D', f'TEMP={root}',
           '-D', f'NODE={node}', '-D', f'STATE={state}', '-f', str(profile), str(node), str(cli)]
    env = dict(HOME=str(state), TMPDIR=str(state), PATH='/usr/bin:/bin', DO_NOT_TRACK='1',
               OPENSSL_CONF='/dev/null', CLINE_TELEMETRY_DISABLED='1', npm_config_offline='true',
               NO_COLOR='1', LANG='en_US.UTF-8')

    def run(*args):
        proc = subprocess.Popen([*cmd, *args], cwd=project, env=env, stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                start_new_session=True)
        try:
            output, _ = proc.communicate(timeout=40)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.communicate()
            raise RuntimeError('Cline timed out') from None
        require(proc.returncode == 0, 'Cline did not exit cleanly')
        return output

    require(run('--version').strip() == '2.14.0', 'Expected Cline CLI 2.14.0')
    run('auth', '--config', str(config), '-p', 'openai', '-b', url+'/v1', '-k', key, '-m', 'qwen4-off')
    settings = json.loads((config/'data/globalState.json').read_text())
    require(settings.get('openAiBaseUrl') == url+'/v1' and all(
        settings.get(mode+'ModeApiProvider') == 'openai' and
        settings.get(mode+'ModeOpenAiModelId') == 'qwen4-off' for mode in ('act','plan')),
        'Wrong Cline provider')
    return run, project, config


def digest(project):
    return {f.name: sha256(f.read_bytes()).digest() for f in project.iterdir()}


def exercise(root, server):
    run, project, config = sandbox(root, f'http://127.0.0.1:{server.server_port}', server.key)
    for name, content in FILES.items():
        (project/name).write_text(content)
    original = digest(project)
    task = None
    turns = []
    for index, question in enumerate(QUESTIONS):
        if index == len(QUESTIONS)-1:
            (project/'defaults.txt').write_text('format=REPLACED_92\n')
        before = digest(project)
        output = run('--config', str(config), '--act', '--timeout', '35', '--json',
                     *(['--taskId', task] if task else []), question)
        require(before == digest(project), 'Unexpected project changes')
        events = [json.loads(s) for s in output.splitlines() if s.startswith('{')]
        answers = [e['text'].strip() for e in events if e.get('say') == 'completion_result']
        require(answers and answers[-1] == ANSWERS[index], 'Unexpected client answer')
        tasks = [d for d in (config/'data/tasks').iterdir() if d.is_dir()]
        require(len(tasks) == 1 and (task is None or tasks[0].name == task), 'Changed task ID')
        task = tasks[0].name
        ui = (tasks[0]/'ui_messages.json').read_text()
        require(len(server.calls) == 3 + index, 'Unexpected request count')
        turns.append(dict(stale=original != before,
                          ui_answers=sum(value in ui for value in ANSWERS[:index+1])))
    return turns, dict(project=str(project), task_id=task, saved_project=str(project), saved_task_id=task)


def trial(analyse):
    with tempfile.TemporaryDirectory(prefix='cline55-', dir='/private/tmp') as root, \
            ThreadingHTTPServer(('127.0.0.1', 0), Peer) as server:
        server.calls = []
        server.key = secrets.token_urlsafe(24)
        server.lock = threading.Lock()
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            turns, scope = exercise(Path(root), server)
            return analyse(server.calls, turns, scope)
        finally:
            server.shutdown()


def plain(message):
    content = message['content']
    return content if isinstance(content, str) else '\n'.join(part['text'] for part in content)


def byte_count(messages):
    return sum(len(plain(m).encode('utf-8')) for m in messages)


def analyse(calls, turns, scope):
    """Compare each original request with a temporary view. Never send selected data."""
    from chat.history55 import select

    require(len(calls) == len(REPLIES) and len(turns) == len(QUESTIONS), 'Incomplete trial')
    rows = []
    for i, messages in enumerate(calls):
        snapshot = deepcopy(messages)
        stale = i >= len(READS) and turns[i-len(READS)]['stale']
        view = select(messages, stale=stale, **scope)
        require(view.messages == snapshot == messages and view.route == 'full' and
                view.indices == tuple(range(len(messages))), 'Changed a tool-bearing request')
        joined = '\n'.join(plain(m) for m in messages)
        for j, (name, source) in enumerate(FILES.items()):
            require((source.splitlines()[0] in joined) == (i > j), 'Unexpected file result')
            require((any(m['role'] == 'assistant' and plain(m).strip() == READS[j]
                         for m in messages)) == (i > j), 'Unexpected action')
        if stale:
            require(view.reason == 'stale' and all(not view.retains(k, 'KIT_615')
                    for k in view.indices), 'Stale evidence eligible for reuse')
        if i >= len(READS):
            k = i-len(READS)
            require(all(q in joined for q in QUESTIONS[:k+1]), 'Missing original request')
            require(turns[k]['ui_answers'] == k+1, 'Missing visible completion')
            require('KIT_615' in plain(messages[-1]) and
                    (k == 0 or QUESTIONS[k] in plain(messages[-1])),
                    'Unexpected resumed message layout')
            rows.append(dict(full_bytes=byte_count(messages), selected_bytes=byte_count(view.messages),
                             messages=len(messages), reason=view.reason,
                             prompts=sum(q in joined for q in QUESTIONS[:k+1]),
                             prior_answers=sum(a in joined for a in ANSWERS[:k]),
                             ui_answers=turns[k]['ui_answers']))
    for key, opts in [('scope',dict(project='other')), ('scope',dict(task_id='other')),
                      ('pending',dict(pending=True))]:
        current = deepcopy(calls[3])
        view = select(current, **(scope | opts))
        require(view.reason == key and view.route == 'full' and
                view.messages == current == calls[3], 'Invalid boundary fallback')
    return dict(requests=len(calls), reads=len(READS), resumes=len(turns)-1, turns=rows)


if __name__ == '__main__':
    print(json.dumps(trial(analyse), indent=2))
