"""Exercise the two chat helpers locally on boost. No browser, tools or generated code."""
import hashlib
import json
from pathlib import Path
import sys
import time

from transport import idle

ROOT = Path(sys.argv[1])
sys.path.insert(0, str(ROOT/'chat'))
import server
import editor
import specialists
import clarification

send = server.post
calls = []


def traced(path, data):
    if path == 'v1/chat/completions':
        idle()
        calls.append(data['messages'])
    return send(path, data)


def browser(prompt):
    app = server.Chat(None)
    rows = []
    job = dict(question=prompt, mode='off', check_task=True, think='short')
    app.action(dict(job, op='prepare', draft_ahead=True), rows.append)
    check = rows[-1]
    if check.get('check_failed'):
        return '', 'invalid'
    if check['understanding']['ask']:
        return '', 'asked'
    app.action(dict(job, op='confirm', ticket=check['ticket']), rows.append)
    return app.transcript[-1][1], rows[-1]['done']


def run(job):
    task = job['question']
    key = job['skill']
    path = job['path']
    system = 'Return only the requested result. Do not use tools.'
    if path == 'browser':
        return browser(task)
    if path == 'cline':
        task = f'<task>/{key} {task}</task>'
    if path == 'system':
        system = '/'+key+'\n'+system
    if path == 'bypass':
        task = '/plain '+task
    app = editor.Editor(traced, idle=False)
    try:
        messages = [dict(role='system', content=system),dict(role='user', content=task)]
        events = list(app.handle(dict(model='qwen4',messages=messages)))
        if len(calls)==1:
            return '', 'asked'
        if calls[-1][0] != messages[0]:
            raise ValueError('System changed')
        return ''.join(part for part, _ in events), events[-1][1]
    except clarification.InvalidCheck:
        return '', 'invalid'
    finally:
        app.close()


if __name__ == '__main__':
    server.post = traced
    log = Path(Path('logs/latest').read_text().strip())
    with (ROOT/'answers.private').open('x') as out:
        for job in json.loads((ROOT/'jobs.json').read_text()):
            calls.clear()
            start = time.monotonic()
            offset = log.stat().st_size
            answer, stop = run(job)
            elapsed = round(time.monotonic()-start, 5)
            with log.open('rb') as f:
                f.seek(offset)
                routes = [s.split(b'qwen4_route=')[1].split()[0].decode() for s in f if b'qwen4_route=' in s]
            if len(calls)!=len(routes):
                raise ValueError('Unmatched requests')
            name = job['skill']
            content = editor.text(calls[-1][-1])
            expected = specialists.select('/'+name+' task')['guidance']
            marker = 'GA1A specialist guidance'
            applies = job['path'] != 'bypass'
            ok = (len(calls)==2 and marker not in str(calls[0]) and job['question'] in content
                  and content.count(marker)==int(applies) and (expected in content)==applies)
            print(json.dumps(answer),file=out,flush=True)
            print(json.dumps(dict(id=job['id'], path=job['path'], skill=name, matched=ok,
                finish=stop, routes=routes, wall_s=elapsed,
                answer_sha256=hashlib.sha256(answer.encode()).hexdigest())),flush=True)
    idle()
