"""Synthetic smoke test under the same client guard as Round 27. No answer text logged."""
import json
from pathlib import Path
import signal
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent/'chat'))
import server


def idle():
    with server.local.open(server.JETSON+'slots',timeout=5) as response:
        slots=json.load(response)
    if len(slots)!=1 or slots[0]['is_processing'] is not False:
        raise RuntimeError('Expected one idle slot')


def main():
    signal.alarm(180)
    chat=server.Chat(None)
    counts=[]
    post=server.post

    def record(path, payload):
        if path=='v1/chat/completions':
            counts.append((len(payload['messages']),payload.get('cache_prompt')))
        return post(path,payload)

    server.post=record
    try:
        for turn,(text,want) in enumerate([
                ('What does Python print for print(12 + 7)? Reply with only the integer.', '19'),
                ('What does Python print for print(40 + 43)? Reply with only the integer.', '83'),
                ('What does Python print for print(20 + 11)? Reply with only the integer.', '31'),
                ('What does Python print for print(22 + 7)? Reply with only the integer.', '29')]):
            idle()
            events=[]
            counts.clear()
            check=(False,True,'short',False)[turn]
            chat.ask(text,'off',events.append,verify=check)
            row=events[-1]
            valid=(chat.history[-1]['content'].strip()==want and row['done']=='stop' and
                   counts==[(2*turn+1,True)]+([(1,False)] if check else []) and
                   (row['review']['status']=='same' if check else row['review'] is None))
            print(json.dumps(dict(verify=check,calls=len(counts),passed=valid,elapsed_s=row['elapsed'],
                                  review_s=(row['review'] or {}).get('elapsed'))),flush=True)
            if not valid:
                raise RuntimeError('Check response or dispatch')
        idle()
        for short in (False,True):
            amended=server.answer_check.review(text,'33','stop',record,server.capacity,short=short)
            print(json.dumps(dict(short=short,status=amended['status'],
                                  corrected=amended.get('suggestion','').strip()=='29',
                                  elapsed_s=amended.get('elapsed'))),flush=True)
            idle()
    finally:
        server.post=post
        signal.alarm(0)


if __name__=='__main__':
    main()
