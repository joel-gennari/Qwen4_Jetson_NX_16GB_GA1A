"""Run fresh browser sessions and save only final responses privately."""
from helpers import ROOT, server, calls, traced, idle, hashlib, json, time, design_route


def ask(job):
    calls.clear()
    automatic = job['arm'] == 'auto'
    text = job['question']
    question = ('/auto-design ' if automatic else '') + text
    options = dict(question=question, mode='off', think='full', check_task=True, verify='short')
    chat = server.Chat(None)
    events = []
    chat.action(dict(op='prepare', draft_ahead=True, **options), events.append)
    check = events[-1]
    key = events[0]['context'].get('specialist', {}).get('key', 'general')
    votes = [c['messages'] for c in calls if c['max_tokens'] == 12]
    expected = [[dict(role='user', content=design_route.selector(text, flip))]
                for flip in (False, True)] if automatic else []
    if votes != expected:
        raise ValueError('Unexpected selector inputs')
    row = dict(id=job['id'], arm=job['arm'], selected=key)
    if check.get('check_failed') or check['understanding']['ask']:
        row.update(finish='invalid' if check.get('check_failed') else 'asked', review=None)
        return row, [None, None]
    chat.action(dict(op='confirm', ticket=check['ticket'], **options), events.append)
    result = events[-1]
    first = chat.transcript[-1][1]
    review = result['review']
    solver = calls[len(expected)+1]
    if (first != chat.history[-1]['content'] or text not in solver['messages'][-1]['content']
            or solver.get('reasoning_budget_tokens') != 1536 or not result['thought']
            or solver['max_tokens'] != 16384):
        raise ValueError('Check answer, input and thinking')
    second = first if review['status'] == 'same' else review.get('suggestion')
    row.update(finish=result['done'], review=review['status'], thought=result['thought'],
               generated=result['stages']['generated'], cached=result['cached'])
    return row, [first, second]


def run():
    server.post = traced
    with (ROOT/'answers.private').open('x') as out:
        for job in json.loads((ROOT/'jobs.json').read_text()):
            start = time.monotonic()
            row, pair = ask(job)
            raw = json.dumps(pair)
            print(raw, file=out, flush=True)
            row.update(calls=len(calls), wall_s=round(time.monotonic()-start, 4),
                       pair_sha256=hashlib.sha256(raw.encode()).hexdigest())
            print(json.dumps(row), flush=True)
    idle()


if __name__ == '__main__':
    run()
