"""Synthetic inventory code with unrelated files and distributed facts. No real project input."""
import argparse
import ast
import re
import hashlib
import json
import time
import urllib.request

def call(path, body):
    req=urllib.request.Request(f"http://127.0.0.1:{args.port}/"+path,json.dumps(body).encode(),{"Content-Type":"application/json"})
    with urllib.request.urlopen(req,timeout=750) as response:
        return json.load(response)

def source(n):
    modules=[]
    for i in range(n):
        text = (f"# stock/location_{i:04d}.py\n"
                f"def available_{i:04d}(stock, held):\n"
                f"    return max(0, stock - held - {(i*173+41)%401})\n")
        if i==n//20: text+='# dispatch/routes.py\nDEFAULT_DEPOT = "cedar"\nAUDIT_TOPIC = "amber-owl"\n'
        if i==n//2: text+='# stock/rules.py\nRESERVE = {"birch": 73, "cedar": 19, "elm": 28}\nRETRY_LIMIT = 6\n'
        if i==n*19//20: text+='# api/stock.py\nfrom dispatch.routes import DEFAULT_DEPOT\nfrom stock.rules import RESERVE\ndef usable(on_hand):\n    return on_hand - RESERVE[DEFAULT_DEPOT]\nERROR_CODE = "pale-lake"\n'
        modules.append(text)
    return 'Read the following Python project extracts. Questions follow the files.\n\n'+'\n'.join(modules)

def count(text):
    return len(call('tokenize',dict(content=text,add_special=False))['tokens'])

def request(label,messages,expected,code=False):
    t=time.monotonic()
    response=call('v1/chat/completions',dict(model='qwen4',messages=messages,temperature=0,
                                            seed=1,cache_prompt=True,max_tokens=96))
    elapsed=time.monotonic()-t
    choice=response['choices'][0]
    answer=choice['message']['content']
    if code:
        match=re.fullmatch(r'```(?:python|py)?\s*(.*?)\s*```',answer.strip(),re.S)
        try:
            correct=ast.dump(ast.parse(match.group(1) if match else answer.strip()))==ast.dump(ast.parse(expected))
        except SyntaxError:
            correct=False
    else:
        try: correct=json.loads(answer)==expected
        except ValueError: correct=False
    print(json.dumps(dict(case=label,wall_s=round(elapsed,3),expected=expected,answer=answer,
                          correct=correct,finish=choice['finish_reason'],timings=response['timings'])),flush=True)
    return dict(role='assistant',content=answer)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('tokens',type=int)
    p.add_argument('--port',type=int,default=18094)
    p.add_argument('--edit',action='store_true')
    args=p.parse_args()
    n=round(args.tokens/36)
    for _ in range(4):
        text=source(n)
        size=count(text)
        if abs(size-args.tokens)<64: break
        n=round(n*args.tokens/size)
    assert abs(size-args.tokens)<128
    print(json.dumps(dict(case='input',tokens=size,modules=n,sha256=hashlib.sha256(text.encode()).hexdigest())),flush=True)
    q1='\nGive the values of AUDIT_TOPIC, RETRY_LIMIT, and ERROR_CODE in that order. Return only a JSON array.'
    q2='What is DEFAULT_DEPOT, its entry in RESERVE, and the value of usable(100)? Return only a JSON array of these three values.'
    q3='\nWhat is the reserve for birch, then the reserve for elm? Return only a JSON array of the two numbers.'
    first=dict(role='user',content=text+q1)
    ans=request('three_locations',[first],['amber-owl',6,'pale-lake'])
    request('followup',[first,ans,dict(role='user',content=q2)],['cedar',19,81])
    request('new_question',[dict(role='user',content=text+q3)],[73,28])
    if args.edit:
        q4='\nEdit the usable function in api/stock.py. Wrap its existing return expression in max(0, expression) so stock never goes negative. Preserve all identifiers. Return only the complete function, no imports or prose.'
        request('code_edit',[dict(role='user',content=text+q4)],
                'def usable(on_hand):\n    return max(0, on_hand - RESERVE[DEFAULT_DEPOT])',code=True)
