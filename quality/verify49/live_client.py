"""Use real chat helpers with synthetic requests and no tools."""
import hashlib
import json
from pathlib import Path
import sys
import time

from transport import idle

ROOT = Path(sys.argv[1])
sys.path.insert(0, str(ROOT/'chat'))
import editor
import server
import design_route
import answer_check

send = server.post
calls = []


def traced(path, body):
    if path == 'v1/chat/completions':
        idle()
        calls.append(body)
    return send(path, body)


def browser(question, adaptive):
    app = server.Chat(None)
    rows = []
    options = dict(question=('/auto-design ' if adaptive else '') + question,
                   mode='off', check_task=True, think='short', verify='short')
    app.action(dict(op='prepare', draft_ahead=True, **options), rows.append)
    check = rows[-1]
    key = rows[0]['context'].get('specialist', {}).get('key', 'general')
    if check.get('check_failed') or check['understanding']['ask']:
        return '', 'invalid' if check.get('check_failed') else 'asked', key, None, None
    app.action(dict(op='confirm', ticket=check['ticket'], **options), rows.append)
    result = rows[-1]
    original = app.transcript[-1][1]
    review = result['review']
    if app.history[-1]['content'] != original:
        raise ValueError('First answer changed')
    second = original if review['status'] == 'same' else review.get('suggestion')
    return original, result['done'], key, review['status'], second


def api(question, adaptive):
    app = editor.Editor(traced, idle=False)
    system = ('/auto-design\n' if adaptive else '') + 'Follow the requested format. No tools.'
    messages = [dict(role='system', content=system), dict(role='user', content=question)]
    try:
        events = list(app.handle(dict(model='qwen4', messages=messages)))
        key = app.previous_choice(question) if adaptive else 'general'
        if app.pending:
            return '', 'asked', key, None, None
        if calls[-1]['messages'][0] != messages[0]:
            raise ValueError('System message changed')
        return ''.join(part for part, _ in events), events[-1][1], key, None, None
    finally:
        app.close()


def run():
    server.post = traced
    with (ROOT/'answers.private').open('x') as out:
        for job in json.loads((ROOT/'jobs.json').read_text()):
            calls.clear()
            start = time.monotonic()
            question, adaptive = job['question'], job['arm'] == 'auto'
            handler = browser if job['path'] == 'browser' else api
            answer, finish, key, review, second = handler(question, adaptive)
            votes = [c['messages'] for c in calls if c['max_tokens'] == 12]
            expected = [[dict(role='user', content=design_route.selector(question, flip))]
                        for flip in (False, True)] if adaptive else []
            if votes != expected:
                raise ValueError('Unexpected vote inputs')
            n = len(expected)
            if finish == 'stop':
                if len(calls) != n + 2 + int(bool(review)):
                    raise ValueError('Unexpected number of calls')
                prompt = calls[n+1]['messages'][-1]['content']
                if question not in prompt or prompt.count('GA1A specialist guidance') != int(key != 'general'):
                    raise ValueError('Missing or repeated specialist')
                if adaptive and review and (calls[-1].get('qwen4_mode') != 'coding'
                        or calls[-1]['messages'][0]['content'] != answer_check.prompt(
                            '/auto-design ' + question, answer)):
                    raise ValueError('Unexpected verification message')
            raw = json.dumps([answer, second])
            print(raw, file=out, flush=True)
            print(json.dumps(dict(id=job['id'], arm=job['arm'], path=job['path'], selected=key,
                                  finish=finish, review=review, calls=len(calls),
                                  wall_s=round(time.monotonic()-start, 4),
                                  pair_sha256=hashlib.sha256(raw.encode()).hexdigest())), flush=True)
    idle()


if __name__ == '__main__':
    run()
