"""Exercise the bundled workstation peer, including both context sizes and return."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from time import monotonic

from workstation import guard, record, request, require


def exercise(proc, root, job):
    previous = set((Path.home()/'qwen4/runs').glob('tmp*/tmp*/monitor.csv'))
    require(json.loads(proc.stdout.readline())[0]=='ready','Missing peer')
    for model, size in [('ista','8,192'),('ista32','32,768')]:
        require(request(proc,'model',model).endswith(model),'Profile selection')
        require(size+' context' in request(proc,'status','short'),'Profile size')
        start = monotonic()
        answer = request(proc,'pair',[job['prompt'],'short'])
        require(answer, 'No proposal')
        with (root/(model+'.private')).open('x') as out:
            out.write(answer)
        record(dict(name=job['name'],model=model,prompt_sha256=job['prompt_sha256'],
                    sha256=sha256(answer.encode()).hexdigest(),
                    seconds=round(monotonic()-start,3),**guard(previous)))
    require(request(proc,'model','qwen4').endswith('qwen4'),'Restore owner')


if __name__=='__main__':
    root = Path(sys.argv[1])
    peer = (root/'desktop.txt').read_text()
    with subprocess.Popen([sys.executable,'-EsBu','-c',peer],stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE,text=True) as proc:
        try:
            exercise(proc,root,json.loads((root/'requests.json').read_text())[0])
        finally:
            proc.stdin.close()
            proc.wait()
        require(proc.returncode==0,'Peer exit')
    record(dict(restored=True))
