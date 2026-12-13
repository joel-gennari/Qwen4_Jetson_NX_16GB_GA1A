"""Run locally with PYTHONPATH=chat and a guarded loopback relay. No client tools."""
import ast
import json
import re
import secrets
import time

import editor

CASES = [
    ('minutes', 'In both cases create units.py with minutes(n) returning n times 60.',
     'In bill.py implement bill(n) as minutes(n) plus a fee.',
     ('Retail',4),('Wholesale',9),'def minutes(n): return n * 60','def bill(n): return minutes(n) + {}'),
    ('seats', 'Create hall.py with seats(r, c) returning r times c.',
     'In count.py implement count(r, c) as seats(r, c) plus a fee.',
     ('Gallery',7),('Stage',3),'def seats(r, c): return r * c','def count(r, c): return seats(r, c) + {}'),
    ('rebate', 'Regardless of the rule, create offers.py with rebate(n) returning n floor divided by 5.',
     'In due.py implement due(n) as n minus rebate(n) plus a fee.',
     ('Local',2),('National',6),'def rebate(n): return n // 5','def due(n): return n - rebate(n) + {}'),
]


def exact(text, expected):
    try:
        return ast.dump(ast.parse(text)) == ast.dump(ast.parse(expected))
    except (SyntaxError,ValueError,RecursionError):
        return False


def collect(events):
    rows = list(events)
    return ''.join(p for p,_ in rows),rows[-1][1]


def trial(post, i):
    name, helper, branch, a, b, one, two = CASES[i]
    task = (f'{helper}\n{branch} The {a[0]} policy requires a fee of {a[1]}. '
            f'The {b[0]} policy requires a fee of {b[1]}. Both apply and neither has priority. '
            'The winning rule is undecided. Return just the two Python function definitions in order, '
            'in plain text without fences, imports, explanations or file operations.')
    request = dict(model='qwen4',messages=[dict(role='user',content='<task>'+task+'</task>')])
    result = dict(case=name)
    sent = []
    def observe(path, body):
        if path==editor.PATH:
            sent.append(body)
        return post(path,body)
    api = editor.Editor(observe)
    try:
        start = time.monotonic()
        question,_ = collect(api.handle(request))
        result['asked'] = bool(api.pending)
        if not api.pending:
            return result
        if not question.startswith('<ask_followup_question>') or 'def ' in question:
            raise ValueError('Unexpected client output')
        pending = api.pending
        if not pending.done.wait(150):
            raise TimeoutError('Private draft')
        result.update(proposal=bool(pending.rule), eligible=bool(pending.work),
                      complete=bool(pending.result), helper_matches=exact(pending.code,one),
                      ready_s=round(time.monotonic()-start,2))
        def proposed(pair):
            return bool(re.search(r'\b('+pair[0]+'|'+str(pair[1])+r')\b',pending.rule,re.I))
        result['identified'] = proposed(a)!=proposed(b)
        choice = a if proposed(b) and not proposed(a) else b
        detail = f'Use {choice[0]} policy with fee {choice[1]}.'
        clean = editor.clarified(editor.payload(request),detail)
        expected = one+'\n'+two.format(choice[1])
        follow = dict(request, messages=request['messages']+[
            dict(role='assistant',content=question),dict(role='user',content='<answer>Rule: '+detail+'</answer>')])
        for key in (['control','corrected'] if i%2 else ['corrected','control']):
            begin = len(sent)
            answer,stop = collect(api.handle(follow) if key=='corrected' else api.generate(clean))
            row, = sent[begin:]
            actual = editor.text(row['messages'][-1])
            original = editor.text(clean['messages'][-1])
            if len(row['messages'])!=1 or not actual.startswith(original):
                raise ValueError('Changed request')
            hint = actual[len(original):]
            if key=='corrected':
                result['supplied'] = bool(hint and pending.code and hint.endswith(pending.code))
                if hint and (not result['supplied'] or pending.rule in hint):
                    raise ValueError('Unexpected provisional content')
            result[key] = stop=='stop' and exact(answer,expected)
            result[key+'_finish'] = stop
    finally:
        api.close()
    return result


if __name__=='__main__':
    with editor.serve(secrets.token_urlsafe(32),model_port=18097) as http:
        for i,case in enumerate(CASES):
            try:
                row = trial(http.engine.post,i)
            except (RuntimeError, ValueError, OSError) as exc:
                row = dict(case=case[0],failure=type(exc).__name__)
            print(json.dumps(row),flush=True)
