"""Private native driver. No shell commands, untrusted output or reasoning in the receipts."""
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import time

GRID = [(0.15,0.35),(0.15,0.8),(0.55,0.35),(0.55,0.8)]


def compare_experts(data,dest,ask,scores,trace):
    def param(vector,blend=0.25):
        return [','.join(map(str,vector)),blend]

    zero = [0]*4
    base, fixed = param(zero,0),param(zero)
    if trace:
        for prompt in data['code'][:4]:
            for setting in (fixed,data['learned']):
                row,_ = ask(setting,prompt,steps=8)
                print(json.dumps(dict(row,param=setting)),flush=True)
        return
    ask(base,'>>> print(2 + 2)\n',4)
    controls = [scores(s,'train') for s in (base,fixed)]
    fit = []
    best = controls[1]
    vector = zero.copy()
    for i in range(4):
        trials = [(best,vector[i])]
        for v in (-0.5,0.5):
            p = vector.copy()
            p[i] = v
            item = scores(param(p),'train')
            fit.append(item)
            trials.append((item,v))
        best,vector[i] = min(trials,key=lambda pair:pair[0]['loss'])
    arms = [base,fixed,best['param']]
    print(json.dumps(dict(controls=controls,fit=fit,arms=arms)),flush=True)
    print(json.dumps([scores(s,'test') for s in arms]),flush=True)
    with open(dest+'.private','x') as out:
        for i,prompt in enumerate(data['code']):
            for j in range(3):
                k = (i+j)%3
                row,text = ask(arms[k],prompt,steps=64)
                print(json.dumps(text),file=out,flush=True)
                print(json.dumps(dict(row,arm=k,index=i)),flush=True)


def main(folder, dest, start):
    data = json.loads((folder/'prompts.json').read_text())
    trace = os.getenv('TRACE')=='1'
    run = [str(folder/'probe')]
    if trace:
        run.append(dest+'.ids')
    begin = time.monotonic()
    with subprocess.Popen(run,stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as proc:
        if proc.stdout.readline().strip()!='ready':
            raise RuntimeError('Load failed')
        maps = Path(f'/proc/{proc.pid}/maps').read_text()
        original = 'ORIGINAL_LOOP' in os.environ
        library = Path('lab-20-build') if original else folder
        for lib in (library/'libllama.so.1',Path('dot-experiment/group15/full/libggml-cuda.so.1')):
            if str(lib.resolve()) not in maps:
                raise RuntimeError('Library mismatch')
        print(json.dumps(dict(load_s=round(time.monotonic()-begin,4),start=start)),flush=True)

        def ask(param, prompt, label=-1, steps=1):
            before = time.monotonic()
            proc.stdin.write(f'{param[0]} {param[1]} {steps} {label} {prompt.encode().hex()}\n')
            proc.stdin.flush()
            fields = proc.stdout.readline().split()
            if not fields:
                raise RuntimeError('Missing response')
            result = dict(wall_s=round(time.monotonic()-before,5),prompt_tokens=int(fields.pop(0)))
            if label>=0:
                result.update(loss=float(fields.pop(0)),correct=int(fields.pop(0)))
                if not math.isfinite(result['loss']):
                    raise ValueError('Invalid logits')
            result['tokens'] = len(fields)
            end = fields[-1]=='stop'
            raw = bytes.fromhex(''.join(fields[:-1] if end else fields))
            text = raw.decode(errors='replace').split('\n')[0]
            result.update(digest=hashlib.sha256(text.encode()).hexdigest(),cutoff=not end and b'\n' not in raw)
            return result,text

        def scores(param, split):
            rows = [ask(param,prompt,label)[0] for prompt,label in data[split]]
            return dict(param=param,loss=round(sum(r['loss'] for r in rows)/len(rows),6),
                        correct=sum(r['correct'] for r in rows),rows=rows)

        if data.get('expert'):
            if start!=0:
                raise ValueError('Expert step requires one attention pass')
            compare_experts(data,dest,ask,scores,trace)
        elif trace:
            param = [0,0] if original else data['selected'][str(start)]
            if not original:
                print(json.dumps(ask((0,0.35),data['code'][0],steps=12)[0]),flush=True)
            for prompt in data['code'][:4]:
                print(json.dumps(ask(param,prompt,steps=12)[0]),flush=True)
        else:
            ask((0.15,0.35),'>>> print(2 + 2)\n',4)
            grid = GRID if start else [(0,0)]
            fit = [scores(param,'train') for param in grid]
            best = min(fit,key=lambda x:x['loss'])['param']
            print(json.dumps(dict(fit=fit,selected=best)),flush=True)
            print(json.dumps(scores(best,'test')),flush=True)
            with open(dest+'.private','x') as out:
                for prompt in data['code']:
                    row,text = ask(best,prompt,steps=data.get('limit',64))
                    print(json.dumps(text),file=out,flush=True)
                    print(json.dumps(row),flush=True)
        proc.stdin.close()
        if proc.wait():
            raise RuntimeError('Native client failed')


if __name__=='__main__':
    main(Path(sys.argv[1]),sys.argv[2],int(os.environ['PROBE_START']))
