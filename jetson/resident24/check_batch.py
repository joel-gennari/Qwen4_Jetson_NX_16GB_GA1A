"""Guarded client smoke test. Uses synthetic text, retains no answer or reasoning."""
import json
from pathlib import Path
import sys
import time

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'chat'))
import resident
import server


def message(words):
    return ('Ignore this padding:\n'+' note'*words+
            '\nWhat does Python print for print(37 + 46)? Reply only with the integer.')


def turn(proc, words, adaptive, direct):
    events=[]
    chat=server.Chat(None,session=proc)
    chat.ask(message(words),'off',events.append,lab='direct' if direct else 'off',adaptive=adaptive)
    row=events[-1]
    if (row['done']!='stop' or row['thought'] or bool(row['prompt_batch'])!=adaptive or
            chat.history[-1]['content'].strip()!='83'):
        raise RuntimeError('Unexpected answer or dispatch')
    return dict(tokens=row['prompt']+row['cached'], cached=row['cached'], direct=direct,
                adaptive=adaptive, batch=row['prompt_batch'], elapsed_s=row['elapsed'],
                prompt_ms=row['stages']['prompt_ms'],correct=True)


def long_prompt():
    # Use the native API for a larger input than the browser single-message limit.
    def lines(size):
        return ''.join(f'item_{i:04d} = {i%7}\n' for i in range(size))
    with server.post('tokenize',dict(content=lines(100),add_special=False)) as response:
        sample=len(json.load(response)['tokens'])
    prefix='Ignore the following synthetic data.\n'+lines(22000*100//sample)
    messages=[dict(role='user',content=prefix+'\nReply with just the integer 83.')]
    for index,want in enumerate(('83','64')):
        data=dict(model='qwen4',messages=messages,temperature=0,seed=1,max_tokens=12,
                  stream=False,cache_prompt=bool(index),qwen4_prompt_batch='auto',
                  chat_template_kwargs=dict(enable_thinking=False))
        with server.post('v1/chat/completions',data) as response:
            result=json.load(response)
        t=result['timings']
        batch=server.prompt_batch(t)
        n=t['prompt_n']+t['cache_n']
        answer=result['choices'][0]
        correct=answer['finish_reason']=='stop' and answer['message']['content'].strip()==want
        if not (20000<=n<32000 and batch['limit']==1024 and (t['cache_n']>=19000 if index else not t['cache_n'])):
            raise RuntimeError(f"Long dispatch mismatch: {n} tokens, {t['cache_n']} cached")
        yield dict(tokens=n,cached=t['cache_n'],batch=batch,prompt_ms=t['prompt_ms'],correct=correct)
        messages.extend([dict(role='assistant',content=answer['message']['content']),
                         dict(role='user',content='Reply with just the integer 64.')])


def check(long=False):
    server.JETSON=resident.URL
    start=time.monotonic()
    with resident.session() as process:
        if not process.adaptive:
            raise RuntimeError('Batch-capable session required')
        print(json.dumps(dict(start_s=round(time.monotonic()-start,2))),flush=True)
        # Measure template overhead once. This repeated word is one token.
        warm=turn(process,16,False,True)
        overhead=warm['tokens']-16
        for n,enabled,direct in [(128,True,True),(129,True,False),(512,True,True),(513,True,False),
                                 (513,True,False),(385,True,False),(385,False,False)]:
            row=turn(process,n-overhead,enabled,direct)
            print(json.dumps(row),flush=True)
            if row['tokens']!=n or (enabled and row['batch']['limit']!=(128 if 128<n<=512 else 1024)):
                raise RuntimeError('Wrong boundary')
        if long:
            for row in long_prompt():
                print(json.dumps(row),flush=True)
        end=time.monotonic()
    if process.returncode!=0:
        raise RuntimeError('Restore failed')
    print(json.dumps(dict(restore_s=round(time.monotonic()-end,2))),flush=True)


if __name__=='__main__':
    check('--long' in sys.argv)
