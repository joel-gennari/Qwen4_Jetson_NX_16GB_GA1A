"""Guarded live client. Only visible synthetic answers go to the private review file."""
import json
from pathlib import Path
import signal
import sys
import time

import clarification as c
from issues import ISSUES, inputs
from transport import deadline, digest, idle, request


def call(payload):
    idle()
    log = Path(Path('logs/latest').read_text().strip())
    offset = log.stat().st_size
    signal.alarm(240)
    t = time.monotonic()
    parts = []
    first = finish = timings = None
    thought = False
    with request('v1/chat/completions', payload) as stream:
        for raw in stream:
            if not raw.startswith(b'data: '):
                continue
            if raw.strip() == b'data: [DONE]':
                break
            event = json.loads(raw[6:])
            if event.get('error'):
                raise RuntimeError('Generation failed')
            timings = event.get('timings') or timings
            for choice in event.get('choices', []):
                delta = choice.get('delta', {})
                if delta.get('reasoning_content') or delta.get('reasoning'):
                    thought = True
                parts.append(delta.get('content') or '')
                if first is None and parts[-1].strip():
                    first = round(time.monotonic()-t,5)
                finish = choice.get('finish_reason') or finish
    wall = time.monotonic()-t
    signal.alarm(0)
    with log.open('rb') as stream:
        stream.seek(offset)
        routes = [line.split(b'qwen4_route=')[1].split()[0].decode() for line in stream if b'qwen4_route=' in line]
    if len(routes)!=1 or not timings or finish not in ('stop','length'):
        raise ValueError('Missing request telemetry')
    answer = ''.join(parts)
    metrics = {k:timings[k] for k in ('prompt_n','prompt_ms','cache_n','predicted_n','predicted_ms')}
    if not payload['cache_prompt'] and metrics['cache_n']:
        raise ValueError('Unexpected reuse')
    return answer, dict(metrics, route=routes[0], thought=thought, finish=finish,
                        first_s=first, wall_s=round(wall,5), answer_sha256=digest(answer),
                        prompt_sha256=digest(payload['messages'][0]['content']))


def payload(text, reuse):
    return dict(model='qwen4', messages=[dict(role='user',content=text)], cache_prompt=reuse,
                temperature=0, seed=1, stream=True, max_tokens=3072,
                chat_template_kwargs={'enable_thinking':True}, reasoning_budget_tokens=512)


def run(root):
    signal.signal(signal.SIGALRM, deadline)
    with (root/'answers.private').open('x') as answers:
        def send(name, stage, body):
            answer, row = call(body)
            if stage=='check':
                try:
                    if not row['thought'] or row['finish']!='stop':
                        raise ValueError()
                    row['decision']='ask' if c.parse(answer)['ask'] else 'clear'
                except ValueError:
                    row['decision']='invalid'
            print(json.dumps(answer), file=answers, flush=True)
            print(json.dumps(dict(row,name=name,stage=stage)),flush=True)
            return row.get('decision')
        for i,name in enumerate(ISSUES):
            goal, data, detail = inputs(name)
            text = c.original(goal,data)
            raw = payload(text,False)
            if i%4 in (0,3):
                send(name,'raw',raw)
            plan = c.planning(raw['messages'])
            plan['cache_prompt']=False
            decision = send(name,'check',plan)
            if decision!='invalid':
                chosen = detail if decision=='ask' else ''
                if decision=='ask' and not chosen:
                    chosen='Use the requirements exactly as given.'
                final = c.confirmed(text,chosen)
                send(name,'warm',payload(final,True))
                if chosen:
                    send(name,'cold',payload(final,False))
            if i%4 in (1,2):
                send(name,'raw',raw)
    idle()


if __name__=='__main__':
    run(Path(sys.argv[1]))
