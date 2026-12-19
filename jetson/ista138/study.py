"""Detached 32K budget trials. Only reviewed prompts enter the slot."""
from hashlib import sha256
import json
import time
from unittest.mock import patch


def payload(row):
    return dict(model='qwen4', messages=[dict(role='user', content=row['prompt'])],
                temperature=0, seed=1, presence_penalty=row['penalty'], max_tokens=row['limit'],
                cache_prompt=False, stream=True, timings_per_token=True, qwen4_mode='coding',
                chat_template_kwargs=dict(enable_thinking=True), reasoning_budget_tokens=row['budget'])


def ask(model, row, private):
    from trial import require
    body = payload(row)
    path = '/v1/chat/completions'
    start = time.monotonic()
    with model.http(path+'/input_tokens', dict(body, stream=False)) as response:
        size = json.load(response)['input_tokens']
    require(0 < size <= model.context-body['max_tokens'], 'Input size')
    answer = ''
    done = False
    timing = finish = None
    reasoning_events = boundary = 0
    with model.http(path, body) as stream:
        for line in stream:
            if not line.startswith(b'data:'):
                continue
            if line[5:].strip() == b'[DONE]':
                done = True
                break
            event = json.loads(line[5:])
            timing = event.get('timings') or timing
            for choice in event.get('choices', []):
                delta = choice['delta']
                if delta.get('reasoning_content') or delta.get('reasoning'):
                    reasoning_events += 1
                    if timing:
                        boundary = timing['predicted_n']
                answer += delta.get('content') or ''
                finish = choice.get('finish_reason') or finish
    elapsed = round(time.monotonic()-start, 3)
    require(done and reasoning_events and timing and finish in ('length', 'stop'), 'Stream incomplete')
    require(timing['cache_n'] == 0 and timing['prompt_n'] == size, 'Unexpected reuse')
    answer = answer.strip()
    with private.open('x') as stream:
        stream.write(answer)
    return dict(tokens=size, cached=0, generated=timing['predicted_n'], reasoning_events=reasoning_events,
                reasoning_boundary=boundary, seconds=elapsed, prompt_ms=timing['prompt_ms'],
                gen_ms=timing['predicted_ms'], proposed=timing.get('draft_n', 0),
                accepted=timing.get('draft_n_accepted', 0), finish=finish,
                sha256=sha256(answer.encode()).hexdigest())


def main(out, label):
    from ga1a_os import engine, headless, terminal
    import peer
    import trial
    jobs = json.loads((out/'requests.json').read_text())
    name = jobs[0]['model']
    budget = jobs[0]['budget']
    trial.require(name in ('ista', 'qwen4') and budget in (512, 1024, 2048, 4096)
                  and (label == name + str(budget) or (budget == 4096 and label == name+'4096more')
                       or (name, budget, label) == ('ista', 4096, 'retry4096')),
                  'Invalid run')
    for row in jobs:
        trial.require(row['model'] == name and row['budget'] == budget and row['limit'] == 5120
                      and sha256(row['prompt'].encode()).hexdigest() == row['prompt_sha256'], 'Input changed')

    def workload(model, out):
        trial.require(model.context == 32768 and model.can_repair == (name == 'ista'), 'Wrong deployment')
        for i, job in enumerate(jobs):
            result = ask(model, job, out/f'{i:02}.private')
            job.pop('prompt')
            trial.record(dict(index=i, **job, **result))
        return len(jobs)

    with peer.pause_owner(headless) as (folder, check):
        if name == 'ista':
            router = (peer.ROOT/peer.REPAIR_ROUTER, peer.REPAIR_SHA)
            trial.record(dict(router=router[1]))
            summary = trial.launch(folder, check, out, label, 512, 2, workload, router)
            trial.require(summary['restores'] == 0, 'Unexpected prefix reuse')
        else:
            check()
            pins = engine.entries()
            files = ('models/Qwen4-35B-A3B-UD-IQ1_M-00001-of-00002.gguf', 'models/ple-IQ4_NL.gguf')
            libs = engine.libraries(peer.ROOT, peer.PORT)
            trial.require(libs == engine.LIBRARIES, 'Expected isolated r6 libraries')
            work = folder/label
            work.mkdir()
            path = work/'server.log'
            trial.record(dict(router=pins['router/r6/libllama-server-impl.so']))
            weights = {key: pins[key] for key in files}
            with patch.object(peer, 'WEIGHTS', weights), path.open('xb') as log:
                with peer.running_ista(work, terminal, 32768, ('-lv', '4'), log=log,
                                       batch=1024, libraries=libs) as model:
                    trial.record(dict(label=label, batch=1024, **trial.stats(work)))
                    workload(model, out)
            summary = dict(label=label, **trial.stats(work), **trial.dispatch(path))
            trial.record(summary)
            trial.require(summary['routes'] == summary['coding'] == len(jobs)+1
                          and summary['min_mib'] >= 1300 and summary['max_c'] < 75, 'Dispatch or guard')
    trial.record(dict(restored=True))
