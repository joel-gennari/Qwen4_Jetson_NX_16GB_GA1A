"""Controlled native trial. Keep private prompts and completions off Git."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

MODES = ('8','16','16a','4','4a')


def schedule(count,modes):
    for i in range(count):
        for j in range(len(modes)):
            yield i,modes[(i+j)%len(modes)]


def prompts(stage):
    from quality.norm23.cases import DEV, TEST
    from quality.probe22.bank import code
    tasks = DEV if stage=='dev' else TEST
    return dict(stage=stage,code=[code(t) for t in tasks])


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def ask(proc,mode,prompt,steps):
    start = time.monotonic()
    proc.stdin.write(f'{mode} 0 {steps} -1 {prompt.encode().hex()}\n')
    proc.stdin.flush()
    fields = proc.stdout.readline().split()
    elapsed = time.monotonic()-start
    if len(fields)<2:
        raise RuntimeError('Missing completion')
    length = int(fields.pop(0))
    end = fields[-1]=='stop'
    raw = bytes.fromhex(''.join(fields[:-1] if end else fields))
    body = raw.decode(errors='replace').split('\n')[0]
    return (dict(mode=mode,wall_s=round(elapsed,6),prompt_tokens=length,tokens=len(fields),
                 cutoff=not end and b'\n' not in raw,digest=digest(body),prompt_sha256=digest(prompt)),body)


def main(folder,dest,trace):
    data = json.loads((folder/'prompts.json').read_text())
    command = [str(folder/'probe')]
    if trace:
        command.append(dest+'.weights')
    begin = time.monotonic()
    with subprocess.Popen(command,stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as proc:
        if proc.stdout.readline().strip()!='ready':
            raise RuntimeError('Load failed')
        maps = Path(f'/proc/{proc.pid}/maps').read_text()
        for lib in (folder/'libllama.so.1',Path('dot-experiment/group15/full/libggml-cuda.so.1')):
            if str(lib.resolve()) not in maps:
                raise RuntimeError('Library mismatch')
        print(json.dumps(dict(load_s=round(time.monotonic()-begin,4),stage=data['stage'])),flush=True)
        if trace:
            for mode in MODES:
                print(json.dumps(ask(proc,mode,'# Python 3\ndef double(n):\n    return',3)[0]),flush=True)
        else:
            modes = MODES if data['stage']=='dev' else MODES[:3]
            for mode in modes:
                ask(proc,mode,'# Python 3\ndef double(n):\n    return',3)
            with open(dest+'.private','x') as out:
                for i,mode in schedule(len(data['code']),modes):
                    row,answer = ask(proc,mode,data['code'][i],80)
                    print(json.dumps(answer),file=out,flush=True)
                    print(json.dumps(dict(row,index=i)),flush=True)
        proc.stdin.close()
        if proc.wait():
            raise RuntimeError('Native client failed')


if __name__=='__main__':
    if len(sys.argv)==2 and sys.argv[1] in ('dev','test'):
        print(json.dumps(prompts(sys.argv[1])))
    else:
        main(Path(sys.argv[1]),sys.argv[2],sys.argv[3]=='trace')
