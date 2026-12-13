"""Live synthetic round trip with fixed data, decision and exact cold replay."""
import json
from pathlib import Path
import signal
import sys

root=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'chat'))
import server
from transport import idle


def probe(size):
    idle()
    chat=server.Chat(None)
    q='Read the depot codes. Return only the integer code for the selected depot. Two depots are listed and no selection has been made yet. Ignore the filler.'
    fixed='North: 6742\nFiller:'+(' x'*size)+'\nSouth: 8351\n'
    info='Use the North depot.'
    job=dict(question=q,mode='off',think='short',fixed=fixed,check_task=True)
    events=[]
    captured=[]
    normal=server.post
    def instrument(endpoint,body):
        if endpoint=='v1/chat/completions':
            captured.append(body)
        return normal(endpoint,body)
    server.post=instrument
    try:
        chat.action(dict(job,op='preview'),events.append)
        assert not captured
        chat.action(dict(job,op='prepare',preview=events[-1]['context']['digest']),events.append)
        row=events[-1]
        assert len(captured)==1 and not chat.history
        with (root/'review.private').open('x') as f:
            print(json.dumps(row['understanding']),file=f)
        print(json.dumps(dict(stage='check',asked=bool(row['understanding']['ask']),elapsed=row['elapsed'],
                              bytes=len(fixed.encode()))),flush=True)
        idle()
        chat.action(dict(job,op='confirm',ticket=row['ticket'],detail=info),events.append)
        msg=server.clarification.original(q,fixed)
        final=server.clarification.confirmed(msg,info)
        assert len(captured)==2 and captured[0]['messages'][0]['content'].startswith(msg)
        assert chat.history[0]['content']==final and captured[1]['messages'][0]['content']==final
        assert all(body['cache_prompt'] for body in captured)
        done=events[-1]
        print(json.dumps(dict(stage='warm',prompt_n=done['prompt'],cache_n=done['cached'],
                              prompt_ms=done['stages']['prompt_ms'],wall_s=done['stages']['total_s'],
                              correct=chat.history[-1]['content'].strip()=='6742',thought=done['thought'],
                              finish=done['done'],unchanged=True)),flush=True)
        if done['cached'] < .9*(done['cached']+done['prompt']):
            return
        idle()
        from short import call
        text,metrics=call(dict(captured[-1],cache_prompt=False))
        print(json.dumps(dict(metrics,stage='cold',correct=text.strip()=='6742')),flush=True)
    finally:
        server.post=normal
    idle()


if __name__=='__main__':
    signal.alarm(600)
    probe(int((root/'size').read_text()))
