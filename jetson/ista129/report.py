"""Preserve R124 long and edit qualification and require R126 thinking parity."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from jetson.ista99 import report as paired
from jetson.ista129 import bundle, link
from quality.ista127.report import CONTROL, stats

BASE = CONTROL.parents[1]/'lab-124/ista124/pairs'


def verify(rows, reference):
    for row,old in zip(rows,reference,strict=True):
        a,b = row.copy(),old.copy()
        for key in ('seconds','generation_ms'):
            paired.require(0<a.pop(key) and 0<b.pop(key),'Invalid duration')
        paired.require(a==b and row['generation_ms']<=1000*row['seconds'],'Changed thinking response')


def report(root):
    base = BASE/'qualification.txt'
    paired.require(sha256(base.read_bytes()).hexdigest()==link.RECEIPT,'Original control changed')
    receipt = (root/'qualification.txt').read_text().splitlines()
    expected = base.read_text().splitlines()
    paired.require(receipt[0]==link.PACKED+'  packed.cuh' and receipt[1:-3]==expected[1:-3],
                   'Changed CUDA headers')
    result = paired.report(root,control=bundle.CONTROL,gates=bundle.GATES,
                           dense=bundle.MARKERS,downs=bundle.DOWNS)
    original = list(map(json.loads,(CONTROL/'1.jsonl').read_text().splitlines()[2:]))
    arms = {'tuned':[], 'new':[]}
    for i,mode in enumerate(paired.MODES):
        paired.require((root/f'{i}.rows').read_text().strip()==('4' if mode=='new' else '2'),
                       'Wrong marker')
        arms[mode].extend(map(json.loads,(root/f'{i}.thinking').read_text().splitlines()))
    for mode,rows in arms.items():
        verify(rows,original)
        result[mode]['thinking'] = stats(rows)
    for metric in ('generation_tps','wall_tps'):
        if result['new']['thinking'][metric] < .98*result['tuned']['thinking'][metric]:
            result['retain_isolated'] = False
    return result


if __name__=='__main__':
    print(json.dumps(report(Path(sys.argv[1])),indent=2))
