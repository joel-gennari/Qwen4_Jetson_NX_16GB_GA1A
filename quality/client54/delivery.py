"""Replay one synthetic post-read request. No requests or generated output in the report."""
import argparse
import json
import os
from pathlib import Path
import re
import sys

from quality.client54 import tasks, transport
from quality.loop51.campaign import private, write

sys.path.insert(0,str(transport.REPO/'chat'))
import editor


def remind(body):
    messages = body['messages']
    if (len(messages)<4 or messages[0]['role']!='system' or
            '<attempt_completion>' not in editor.text(messages[0]) or
            messages[-2]['role']!='assistant' or
            not editor.text(messages[-2]).strip().startswith('<read_file>') or
            messages[-1]['role']!='user' or
            not re.match(r"\[read_file for [^\n]+\] Result:", editor.text(messages[-1]))):
        return body
    note = ('Cline XML protocol: if this completes the task, respond only with '
            '<attempt_completion><result>your answer</result></attempt_completion>. '
            'Close both tags. Otherwise continue with the appropriate permitted tool.')
    last = messages[-1]
    content = last['content']
    updated = content+'\n\n'+note if isinstance(content,str) else [*content,dict(type='text',text=note)]
    return dict(body,messages=[*messages[:-1],dict(last,content=updated)])


def grade(response, expected):
    events = response.get('events',[])
    if response['status']!=200:
        return 'transport'
    if not response.get('thought'):
        return 'unconfirmed'
    if [e['stop'] for e in events if 'stop' in e]!=['stop']:
        return 'cutoff'
    text = ''.join(e.get('text','') for e in events).strip()
    if re.search(r'<(read_file|execute_command|write_to_file|replace_in_file|command)\b',text):
        return 'action'
    match = re.fullmatch(r'<attempt_completion>\s*<result>([^<>]+)</result>\s*'
                         r'(?:<task_progress>[^<>]{1,2048}</task_progress>\s*)?</attempt_completion>',text)
    if not match:
        return 'format'
    return 'pass' if match[1].strip()==expected else 'wrong'


def inputs(root, task):
    folder = 'cline_probe2' if task.name=='probe' else 'paired54/cline-'+task.name
    path,body = json.loads((root/folder/'3/input.private').read_text())
    messages = body['messages']
    if (path!='v1/chat/completions' or len(messages)!=4 or
            task.question not in editor.text(messages[1]) or
            task.fixture.splitlines()[0] not in editor.text(messages[-1])):
        raise ValueError('Expected the original synthetic read result')
    base = editor.guided(editor.payload(dict(model='qwen4',messages=messages)),True)
    candidate = remind(base)
    if candidate is base:
        raise ValueError('No matching Cline protocol')
    return dict(base=base,reminder=candidate)


if __name__=='__main__':
    cases = [tasks.PROBE,*tasks.TASKS]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('fixtures',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('task',choices=[t.name for t in cases])
    args = parser.parse_args()
    os.umask(0o077)
    case = next(t for t in cases if t.name==args.task)
    variants = inputs(args.fixtures,case)
    work = private(args.output)
    api = transport.Live(work)
    result = dict(task=case.name,order=[],grades={},guard=api.guards,requests=api.rows)
    try:
        for name in list(variants)[::(-1 if cases.index(case)%2 else 1)]:
            result['order'].append(name)
            row = api('v1/chat/completions',variants[name])
            result['grades'][name] = grade(row,case.expected)
            print(case.name,name,result['grades'][name],flush=True)
    finally:
        write(work/'result.json',result)
