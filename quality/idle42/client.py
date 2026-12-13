"""Disposable guarded client for reviewed synthetic data. No code execution."""
import hashlib
import json
import time
import urllib.request

import answer_check
from fixtures import CASES
from idle_review import Turn
import idle_checks

LOCAL = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def post(path, data):
    req = urllib.request.Request('http://127.0.0.1:8094/'+path, json.dumps(data).encode(),
                                 {'Content-Type':'application/json'})
    return LOCAL.open(req,timeout=180)


def grade(name, text):
    def unique(items):
        if len(dict(items))!=len(items):
            raise ValueError('Duplicate key')
        return dict(items)
    try:
        obj = json.loads(text,object_pairs_hook=unique)
    except (ValueError, RecursionError):
        return 'format'
    if not isinstance(obj,dict):
        return 'format'
    expected = {name+'/limits.py':8, name+'/costs.py':4}
    if set(expected)!=set(obj):
        return 'keys'
    return 'pass' if obj==expected and all(type(n) is int for n in obj.values()) else 'value'


def run():
    pairs = 0
    for name,question,answer,context in CASES[16:]:
        start = time.monotonic()
        card = idle_checks.inspect_answer(question,answer,context)
        row = dict(name=name,initial=grade(name,answer),flag=bool(card),
                   local_ms=round(1000*(time.monotonic()-start),4))
        arms = ['manual']
        if card:
            arms.insert(pairs%2,'focused')
            pairs += 1
        for mode in arms:
            problem = context+'\n\n'+question
            if mode=='focused':
                problem = Turn('',0,question,answer,context,(),finding=card).repair_prompt()
            outcome = answer_check.review(problem,answer,'stop',post,lambda:32768,short=True)
            status = outcome['status']
            result = outcome.get('suggestion',answer)
            row[mode] = dict(status=status,grade=grade(name,result),seconds=outcome['elapsed'],
                             digest=hashlib.sha256(result.encode()).hexdigest())
            if status not in ('same','different'):
                row[mode]['grade']='incomplete'
        print(json.dumps(row),flush=True)


if __name__=='__main__':
    run()
