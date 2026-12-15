"""Data-only Cline-shaped requests for the guarded live client. No file tools."""
import json
import os
from pathlib import Path
import re
import secrets
import sys
import time
from urllib.request import Request, build_opener, ProxyHandler

CASES = (
    ('theme.ini', 'palette.ini', 'SKY', 'MINT'),
    ('east.txt', 'west.txt', 'PEAR', 'PLUM'),
    ('input.cfg', 'output.cfg', 'PINE', 'OAK'),
    ('north.envtxt', 'south.envtxt', 'LAKE', 'RIVER'),
    ('first.ini', 'last.ini', 'DUSK', 'DAWN'),
    ('old.txt', 'new.txt', 'RED', 'BLUE'),
    ('alpha.ini', 'beta.ini', 'OCEAN', 'FOREST'),
    ('top.txt', 'base.txt', 'WIND', 'SNOW'),
    ('summer.cfg', 'winter.cfg', 'LIME', 'ROSE'),
)
SYSTEM = ('You are a Cline coding assistant. To read a file reply only with '
          '<read_file><path>filename</path></read_file>. You can request independent reads '
          'together as separate XML blocks. Wait for results. After both reads reply only with '
          '<attempt_completion><result>answer</result></attempt_completion>.')
READ = re.compile(r'<read_file>\s*<path>\s*([a-z.]+)\s*</path>\s*</read_file>\s*')
DONE = re.compile(r'<attempt_completion>\s*<result>\s*([A-Z]+,[A-Z]+)\s*</result>\s*</attempt_completion>')


def lookup(case, paired, post):
    left, right, a, b = case
    values = {left:a, right:b}
    prefix = f'/read-pair {left} {right} ' if paired else ''
    question = (f'Read {left} and {right}. Return their CODE values in that order, separated '
                'by one comma without spaces. Only read these files.')
    if case in CASES[3:]:
        question += (' Both files exist in this project. Each has a single line CODE=WORD. '
                     'Use Cline read_file to get the contents. Preserve the uppercase words.')
    messages = [dict(role='system', content=SYSTEM),
                dict(role='user', content=f'<task>{prefix}{question}</task>')]
    seen, batches = set(), []
    for _ in range(3):
        answer, stop = post(dict(model='qwen4', messages=messages, max_tokens=3072))
        if stop != 'stop':
            return 'cutoff', batches
        answer = answer.strip()
        done = DONE.fullmatch(answer)
        if done:
            passed = seen == values.keys() and done[1] == a+','+b
            return 'pass' if passed else 'value', batches
        results = []
        pos = 0
        while pos < len(answer):
            read = READ.match(answer, pos)
            if not read or read[1] not in values or read[1] in seen:
                return 'unexpected', batches
            name = read[1]
            seen.add(name)
            results.append(f"[read_file for '{name}'] Result:\nCODE={values[name]}")
            pos = read.end()
        if not results:
            return 'empty', batches
        batches.append(len(results))
        messages.extend([dict(role='assistant',content=answer),
                         dict(role='user',content='\n'.join(results))])
    return 'limit', batches


def trial(api, key, case, paired):
    http = build_opener(ProxyHandler({}))
    def post(body):
        request = Request(f'http://127.0.0.1:{api.server_port}/ga1a/v1/chat/completions',
                          json.dumps(body).encode(), {'Authorization':'Bearer '+key,
                                                      'Content-Type':'application/json'})
        with http.open(request, timeout=300) as response:
            answer, = json.load(response)['choices']
        return answer['message']['content'], answer['finish_reason']

    start = time.monotonic()
    grade, batches = lookup(case, paired, post)
    pending = api.engine.pending
    if pending:
        if not pending.done.wait(180):
            raise RuntimeError('Private draft still running')
        grade = 'clarification'
    seconds = time.monotonic() - start
    steps = [s for r in reversed(api.engine.usage.recent()) for s in r['steps']]
    return dict(paired=paired, grade=grade, batches=batches, seconds=round(seconds,3),
                steps=[{k:s.get(k) for k in ('phase','status','input_tokens','prompt_tokens',
                       'completion_tokens','cached_tokens','thinking_tokens')} for s in steps])


if __name__ == '__main__':
    root = Path(sys.argv[1])
    if Path(f'/proc/{os.getppid()}/cmdline').read_bytes().split(b'\0')[1:4] != [
            b'-B',b'tune/monitor.py',os.fsencode(root/'guard.csv')]:
        sys.exit('Run only via the live guard.')
    sys.path.insert(0, str(root/'chat'))
    import editor
    import transport
    log = Path(Path('logs/latest').read_text().strip())
    offset = log.stat().st_size
    calls = 0
    for i, case in enumerate(CASES):
        for paired in ((True,) if i < 6 else ((True, False) if i%2 else (False, True))):
            transport.idle()
            key = secrets.token_urlsafe(24)
            with editor.serve(key, idle=False) as api:
                row = trial(api, key, case, paired)
            calls += len(row['steps'])
            print(json.dumps(dict(row,case=i)),flush=True)
            transport.idle()
    with log.open('rb') as source:
        source.seek(offset)
        routes = re.findall(rb'qwen4_route=(\w+)', source.read())
    print(json.dumps(dict(calls=calls, dispatches=len(routes))), flush=True)
    if len(routes) != calls or set(routes) - {b'coding',b'edits'}:
        raise RuntimeError('Check dispatch')
