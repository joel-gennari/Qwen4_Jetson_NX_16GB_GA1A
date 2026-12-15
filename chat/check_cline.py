"""Exercise the real Cline CLI against a disposable HTTPS gateway and scripted model."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import socket
import ssl
import time
import urllib.request
import subprocess
import tempfile
import threading
from unittest.mock import patch

import cline_session
import editor
import lan
import server

IP = '127.0.0.1'
MARKER = 'Q4_CLI_967'


class Fixture(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send_json(self,value):
        self.send_response(200)
        self.send_header('Content-Type','application/json')
        self.end_headers()
        self.wfile.write(json.dumps(value).encode())

    def do_GET(self):
        if self.path=='/slots':
            return self.send_json([dict(is_processing=False,n_ctx=32768)])
        self.send_error(404)

    def do_POST(self):
        request = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        if self.path=='/v1/chat/completions/input_tokens' and request.get('stream') is False:
            return self.send_json(dict(input_tokens=11000))
        if self.path=='/tokenize':
            return self.send_json(dict(tokens=[1]))
        if (self.path != '/v1/chat/completions' or request.get('model') != 'qwen4'
                or request.get('stream') is not True or 'Authorization' in self.headers
                or 'X-Api-Key' in self.headers):
            return self.send_error(400)
        if self.server.optimized:
            budget = request.get('reasoning_budget_tokens',0)
            if (budget not in (0,256,512,1536) or request.get('cache_prompt') != (budget!=1536) or
                    request['chat_template_kwargs']['enable_thinking'] != bool(budget)):
                return self.send_error(400)
            self.server.budgets.append(budget)
        prompt = request['messages'][0]['content']
        stage = None
        if isinstance(prompt,str) and 'STAGE: ' in prompt:
            stage = prompt.split('STAGE: ')[-1].splitlines()[0]
            if self.server.turns!=[False,True] or 'fixture.txt' not in prompt or MARKER not in prompt:
                return self.send_error(400)
        found = MARKER in json.dumps(request['messages'])
        self.server.turns.append(found)
        if stage:
            self.server.turns.pop()
            if stage=='PROBE' and json.loads(prompt.splitlines()[-1])[0]['id']!=1:
                return self.send_error(400)
            reply = json.dumps({
                'SCAN':dict(concerns=['Check mapping format']),
                'PROBE':dict(probes=[dict(id=1,rule='YAML mapping',quote=MARKER,case='parse output',
                                          expected='mapping',predicted='scalar')]),
                'VERIFY':dict(findings=[dict(id=1,title='Missing mapping',suggestion='Add the key and parse the result.')])
            }[stage])
        elif request.get('reasoning_budget_tokens') == 1536:
            if (len(request['messages'])!=1 or not prompt.startswith('Compute 17 times 6.\n')
                    or 'fixture.txt' in prompt or request['max_tokens']!=3072):
                return self.send_error(400)
            reply = '{"op":"calc","expr":"17*6"}'
            self.server.turns.pop()
        elif request.get('reasoning_budget_tokens') == 256:
            reply = 'Task: Read the fixture\nPlan: Report the text\nAsk: NONE'
            self.server.turns.pop()
        elif self.server.turns == [False]:
            reply = '<read_file>\n<path>fixture.txt</path>\n</read_file>'
        elif self.server.turns == [False, True]:
            reply = f'<attempt_completion><result>{MARKER}</result></attempt_completion>'
        elif self.server.turns == [False, True, True] and 'last three digits' in json.dumps(request['messages'][-1]):
            reply = f'<attempt_completion><result>{MARKER[-3:]}</result></attempt_completion>'
        else:
            return self.send_error(400)
        self.send_response(200)
        self.send_header('Content-Type', 'text/event-stream')
        self.end_headers()
        start = dict(role='assistant', content=reply)
        if self.server.optimized and budget:
            start.update(reasoning_content='fixture')
        for delta, end in [(start, None), ({}, 'stop')]:
            chunk = dict(id='chatcmpl-fixture', object='chat.completion.chunk',
                         created=1710000000, model='qwen4',
                         choices=[dict(index=0, delta=delta, finish_reason=end)])
            if end:
                chunk['timings'] = dict(prompt_n=1000,cache_n=10000,predicted_n=12)
            self.wfile.write(('data: ' + json.dumps(chunk) + '\n\n').encode())
        self.wfile.write(b'data: [DONE]\n\n')


def check(home, optimized=False, thinking=True, idle=True):
    root = home / 'demo'
    root.mkdir()
    (root / 'fixture.txt').write_text(MARKER + '\n')
    env = dict(PATH=os.environ['PATH'], HOME=str(home), TMPDIR=str(home),
               npm_config_offline='true', NO_COLOR='1', DO_NOT_TRACK='1',
               CLINE_TELEMETRY_DISABLED='1')

    cmd = ['cline']
    def cline(*args):
        result = subprocess.run([*cmd, *args], env=env, cwd=root, capture_output=True,
                                text=True, stdin=subprocess.DEVNULL, timeout=30)
        if result.returncode:
            raise RuntimeError(f'Cline failed with exit code {result.returncode}')
        return result.stdout.strip()

    # Limit this automated tool interaction to the CLI and configuration layout tested.
    if cline('--version') != '2.14.0':
        raise RuntimeError('This optional fixture requires Cline CLI 2.14.0')
    with socket.socket() as sock:
        sock.bind((IP, 0))
        port = sock.getsockname()[1]
    with server.serve(None) as http, ThreadingHTTPServer((IP, 0), Fixture) as model:
        model.turns = []
        model.optimized = optimized
        model.budgets = []
        threading.Thread(target=model.serve_forever, daemon=True).start()
        try:
            with lan.gateway(http, IP, port, model.server_port, idle=idle) as (_, key, ca):
                env['NODE_EXTRA_CA_CERTS'] = str(ca)
                # Only the throwaway loopback key is passed on the command line.
                base = '/ga1a/v1' if optimized else '/v1'
                if optimized:
                    cmd, env = cline_session.configure(home, http.origin+base, key, thinking)
                    env['NODE_EXTRA_CA_CERTS'] = str(ca)
                else:
                    cline('auth', '-p', 'openai', '-b', http.origin + base, '-k', key, '-m', 'qwen4')
                # The second scripted reply returns the marker as plain text, violating
                # a YAML requirement. Only the model review can catch it.
                question = 'Read fixture.txt and report its contents.'
                if optimized:
                    question += ' Return a YAML mapping with the key marker.'
                output = cline('--act', '--timeout', '15', '--json',question)
                events = [json.loads(line) for line in output.splitlines() if line.startswith('{')]
                if model.turns != [False, True] or not any(
                        e.get('say') == 'completion_result' and e.get('text') == MARKER for e in events):
                    raise RuntimeError('Missing file read, follow-up or completion')
                url, review_key = http.review_link.split('#')
                status = urllib.request.Request(url+'/status',headers={'X-Review-Key':review_key})
                ctx = ssl.create_default_context(cafile=str(ca))
                deadline = time.monotonic()+6
                while True:
                    with urllib.request.urlopen(status,context=ctx,timeout=2) as resp:
                        row = json.load(resp)
                    if row['state'] not in ('checking','queued') or time.monotonic()>deadline:
                        break
                    time.sleep(.1)
                if not idle:
                    if row['state']!='off':
                        raise RuntimeError('Disabled review was active.')
                elif optimized:
                    if row['state']!='finding' or row['finding']['title']!='Missing mapping':
                        raise RuntimeError(f'Idle warning missing. Review {row.get("model")}, state {row["state"]}, budgets {model.budgets}.')
                elif row['state']!='waiting':
                    raise RuntimeError('Raw route reached Cline review.')
                if optimized and model.budgets != [256]+[512 if thinking else 0]*2+([512]*3 if idle else []):
                    raise RuntimeError('Unexpected answer or idle review budgets.')
                usage = urllib.request.Request(http.origin+'/ga1a/v1/usage',
                                               headers={'Authorization':'Bearer '+key})
                with urllib.request.urlopen(usage, context=ctx, timeout=2) as resp:
                    requests = json.load(resp)['requests']
                steps = [step for request in reversed(requests) for step in request['steps']]
                expected = ['planner','answer','answer']+(['review']*3 if idle else [])
                if (requests != row['usage'] or [s['phase'] for s in steps] != (expected if optimized else [])
                        or (optimized and requests[-1]['status'] != 'tool_requested')
                        or any(s['status']!='stop' or s['prompt_tokens']!=11000 or
                               s['completion_tokens']!=12 or s['cached_tokens']!=10000 for s in steps)
                        or MARKER in json.dumps(requests)):
                    raise RuntimeError('Incomplete or unsafe Cline request accounting')
                if optimized and thinking and idle:
                    before = model.budgets.copy()
                    output = cline('--act', '--timeout', '15', '--json', '/calculate Compute 17 times 6.')
                    events = [json.loads(line) for line in output.splitlines() if line.startswith('{')]
                    results = [json.loads(e['text']) for e in events if e.get('say')=='completion_result']
                    if (model.budgets != before+[1536] or len(results)!=1 or results[0]['result']!='102'
                            or results[0]['operation']!={'op':'calc','expr':'17*6'}):
                        raise RuntimeError('Missing isolated calculation or extra model request.')
                    with urllib.request.urlopen(status,context=ctx,timeout=2) as resp:
                        status_row = json.load(resp)
                        if (status_row['state']!='waiting' or
                            status_row['usage'][0]['steps'][0]['phase']!='calculator'):
                            raise RuntimeError('Unexpected review of a calculation.')
                    print('Cline /calculate passed one scripted Full request with a checked JSON result.')
        finally:
            model.shutdown()
    print(f'Cline CLI 2.14.0 passed two streaming turns and one local file read on {base} with budgets {model.budgets}. Idle review {row["state"]}.')


def check_resume(home):
    """New CLI home and bridge key for each turn. One synthetic file read in total."""
    project = home/'project'
    project.mkdir()
    source = project/'fixture.txt'
    source.write_text(MARKER)
    with ThreadingHTTPServer((IP,0),Fixture) as model:
        model.optimized, model.budgets, model.turns = True, [], []
        threading.Thread(target=model.serve_forever,daemon=True).start()
        try:
            for resume, prompt, expected in [(False,'Read fixture.txt and report its contents.',MARKER),
                    (True,'Return only its last three digits from our prior exchange.',MARKER[-3:])]:
                with tempfile.TemporaryDirectory(dir=home) as folder, editor.serve(
                        os.urandom(24).hex(),model_port=model.server_port,idle=False) as api:
                    root = Path(folder)
                    base = f'http://{IP}:{api.server_port}{editor.BASE}'
                    cmd, env = cline_session.configure(root,base,api.key,interactive=resume)
                    with cline_session.task_history(root,project,'demo',resume=resume) as extra:
                        run = subprocess.run(cmd+['--act','--timeout','15','--json',*extra,prompt],
                            cwd=project,env=env,capture_output=True,text=True,stdin=subprocess.DEVNULL,timeout=30)
                        rows = [json.loads(line) for line in run.stdout.splitlines() if line.startswith('{')]
                        # The CLI repeats the old completion before the follow-up.
                        answers = [e.get('text') for e in rows if e.get('say')=='completion_result']
                        if run.returncode or answers!=([MARKER,expected] if resume else [expected]):
                            raise RuntimeError('Missing Cline result in saved-session fixture.')
        finally:
            model.shutdown()
        if model.turns!=[False,True,True] or source.read_text()!=MARKER or list(project.iterdir())!=[source]:
            raise RuntimeError('Missing replay or unexpected project changes.')
    print('Cline resumed a synthetic task with a fresh profile and key. One file read across both launches.')


if __name__ == '__main__':
    for optimized, thinking, idle in [(False,True,True), (True,True,False), (True,True,True), (True,False,True)]:
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, HOME=str(Path(tmp).resolve())):
            check(Path.home(), optimized, thinking, idle)
    with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, HOME=str(Path(tmp).resolve())):
        check_resume(Path.home())
