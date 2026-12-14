"""Run native loopback route checks through guarded device batches."""
import json
import os
from pathlib import Path
import sys

from quality.client54.transport import Live

TOOLS = [dict(name='Read', description='Read a file',input_schema=dict(type='object',
         properties=dict(file_path=dict(type='string')),required=['file_path']))]


def check(backend):
    body = dict(model='qwen4',max_tokens=96,stream=True,temperature=0,tools=TOOLS,
                messages=[dict(role='user',content='Read only fixture.txt using the Read tool.')])
    out = {}
    for name,path,request in [
        ('count','v1/messages/count_tokens',body),
        ('oversize','v1/messages/count_tokens',dict(body,messages=[dict(role='user',content=' xy'*33000)])),
        ('tools','v1/messages',body),
        ('chat_count','v1/chat/completions/count_tokens',
         dict(model='qwen4',messages=body['messages']))]:
        row = backend(path, request)
        out[name] = dict(backend.rows[-1])
        if 'data' in row:
            out[name]['count'] = row['data'].get('input_tokens')
        if 'events' in row:
            out[name].update(read=any(e.get('tool')=='Read' for e in row['events']),
                             stop=[e['stop'] for e in row['events'] if 'stop' in e])
        print(name, out[name], flush=True)
    return out


if __name__ == '__main__':
    from quality.loop51.campaign import private, write
    os.umask(0o077)
    root = private(Path(sys.argv[1]))
    api = Live(root)
    write(root/'probe.json',dict(checks=check(api),guards=api.guards))
