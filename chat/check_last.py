"""Probe deferred review on synthetic text, without recording any reply."""
from pathlib import Path
import json
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent/'chat'))
import server


def main():
    with server.local.open(server.JETSON+'slots',timeout=5) as response:
        if [row['is_processing'] for row in json.load(response)]!=[False]:
            raise RuntimeError('Expected idle slot')
    chat=server.Chat(None)
    events=[]
    counts=[]
    send=server.post

    def traced(path,data):
        if path=='v1/chat/completions':
            counts.append([len(data['messages']),data.get('reasoning_budget_tokens',0)])
        return send(path,data)

    server.post=traced
    try:
        chat.ask('What does Python print for print(32 + 16)? Reply with just the integer.',
                 'off',events.append)
        answer=chat.history[-1]['content']
        if answer.strip()!='48' or counts!=[[1,0]]:
            raise RuntimeError('Initial answer or dispatch mismatch')
        job=dict(op='review',review_id=events[-1]['review_id'])
        chat.action(job,events.append)
        review=events[-1]['reviewed']
        try:
            chat.action(job,events.append)
        except ValueError:
            pass
        else:
            raise RuntimeError('Duplicate review accepted')
        if (review['status']!='same' or counts!=[[1,0],[1,512]] or
                chat.history[-1]['content']!=answer or len(chat.history)!=2 or
                chat.state()['review_id'] is not None):
            raise RuntimeError('Unexpected review')
        print(json.dumps(dict(calls=len(counts),original_retained=True,duplicate_rejected=True,
                              status=review['status'],elapsed_s=review['elapsed'])))
    finally:
        server.post=send


if __name__=='__main__':
    main()
