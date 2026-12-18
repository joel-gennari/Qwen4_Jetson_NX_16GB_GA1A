"""Verify a standalone repair and ordinary chat with the exact bundled peer."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from time import monotonic

from workstation import guard, record, request, require, source


def exercise(proc, job):
    previous = set((Path.home()/'qwen4/runs').glob('tmp*/tmp*/monitor.csv'))
    require(json.loads(proc.stdout.readline())[0] == 'ready','Missing peer')
    require(request(proc,'model','ista32').endswith('ista32'),'Profile selection')
    status = request(proc,'status','short')
    require(all(item in status for item in ('32,768 context','Exact prefix reuse','/repair')),
            'Unverified route')
    start = monotonic()
    result = request(proc,'repair',job['prompt'])
    label = 'GA1A · Short'
    require(result.startswith(label),'Unexpected answer')
    digest = sha256(result[len(label):].strip().encode()).hexdigest()
    record(dict(name=job['name'],sha256=digest,seconds=round(monotonic()-start,3),**guard(previous)))
    for kind, text in [('first',source(156,'BLUE')),
                       ('follow','Repeat the earlier start, middle and end codes. Only three words, separated by spaces.')]:
        start = monotonic()
        value = request(proc,'chat',[text,False,'short'])
        require(value.endswith('RED JADE BLUE'),'Recall failure')
        record(dict(kind=kind,match=True,seconds=round(monotonic()-start,3),**guard(previous)))
    require(request(proc,'model','qwen4').endswith('qwen4'),'Restore owner')


if __name__ == '__main__':
    root = Path(sys.argv[1])
    peer = (root/'desktop.txt').read_text()
    with subprocess.Popen([sys.executable, '-EsBu', '-c', peer], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, text=True) as process:
        try:
            exercise(process,json.loads((root/'traded.json').read_text())[0])
        finally:
            process.stdin.close()
            process.wait()
        require(process.returncode == 0, 'Peer exit')
    record(dict(restored=True))
