"""Verify identical CUDA, scheduler dispatch, output hashes and both workloads."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from jetson.ista99 import report as paired
from jetson.ista129 import bundle as old, report as previous
from jetson.ista130 import bundle, link
from quality.ista127.report import CONTROL, stats


def report(root):
    pin = sha256((root/'cuda.txt').read_bytes()).hexdigest()
    cuda, = [name for name,digest in bundle.PINS.items() if digest==pin]
    receipt = (root/'qualification.txt').read_text().splitlines()
    paired.require(len(receipt)==4 and all(re.fullmatch(r'[0-9a-f]{64}  '+re.escape(name),line)
                   for name,line in zip(['control.so','context.cpp','context.o','libllama.so.1'],receipt))
                   and receipt[0].split()[0]==link.ENGINE and receipt[3].split()[0]!=link.ENGINE,
                   'Check shortlist build')
    result = paired.report(root,control=cuda,gates=old.GATES,dense=old.MARKERS,downs=old.DOWNS,engine=True)
    result['cuda'] = cuda
    original = list(map(json.loads,(CONTROL/'1.jsonl').read_text().splitlines()[2:]))
    arms = {'tuned':[], 'new':[]}
    for i,mode in enumerate(paired.MODES):
        paired.require((root/f'{i}.rows').read_text().strip()==('4' if cuda=='ista129' else '2'),
                       'Changed gate marker')
        counts = json.loads((root/f'{i}.hits').read_text())
        paired.require(0<counts['hits']<=counts['tries'] if mode=='new' else counts==dict(hits=0,tries=0),
                       'Missing or unexpected hits')
        result['arms'][i]['scheduler'] = counts
        arms[mode].extend(map(json.loads,(root/f'{i}.thinking').read_text().splitlines()))
    for mode,rows in arms.items():
        previous.verify(rows,original)
        result[mode]['thinking'] = stats(rows)
    for metric in ('generation_tps','wall_tps'):
        if result['new']['thinking'][metric] < .98*result['tuned']['thinking'][metric]:
            result['retain_isolated'] = False
    return result


if __name__=='__main__':
    print(json.dumps(report(Path(sys.argv[1])),indent=2))
