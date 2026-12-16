"""Single-job harness. Only a fresh synthetic scaffold is permitted."""
import hashlib
import json
import os
from pathlib import Path
import sys
import time

from ga1a_worker import engine, jobs, provider
from .task import plan
from .verify import verify


def run(root, port):
    os.umask(0o077)
    root=root.resolve()
    if Path.cwd().resolve() in root.parents:
        raise ValueError('Use a private folder')
    root.mkdir(mode=0o700)
    spec=plan()
    project=root/'game'
    project.mkdir()
    for step in spec['steps']:
        (project/step['target']).write_text('\n')
    q=jobs.Queue(root/'queue')
    key=q.submit(project,spec,allow_read=True,allow_edits=True)['id']
    start=time.monotonic()
    events=[]
    def check(contract,files):
        result=verify(contract,files)
        events.append(dict(contract=contract, failures=[item['rule'] for item in result]))
        return result
    model=provider.LocalModel(port)
    for _ in range(spec['max_attempts']+1):
        before=engine.control(q,key,'status')
        events.clear()
        engine.serve(q,model,once=True,verifier=check)
        status=engine.control(q,key,'status')
        print(json.dumps({k:status[k] for k in ('status','attempts','done','failed','reason','stops')} |
                         dict(events=events)),flush=True)
        if status['status'] not in engine.RUNNABLE or status['attempts']==before['attempts']:
            break
    hashes={path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in project.iterdir()}
    print(json.dumps(dict(status=status['status'],usage=status['usage'],sha256=hashes,
                          seconds=round(time.monotonic()-start,3))),flush=True)
    if status['status']!='complete':
        raise SystemExit(1)


if __name__=='__main__':
    run(Path(sys.argv[1]),int(sys.argv[2]))
