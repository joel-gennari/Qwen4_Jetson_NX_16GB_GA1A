"""Derive the confirmation arms only from reviewed development receipts."""
from pathlib import Path
import json
from ista.check import LAB
from quality.ista110.report import report, MODELS, require
from quality.ista110.bundle import freeze, HERE


def selection(dev):
    locked = {m:dev[m]['selected'] for m in MODELS}
    conditions = tuple(dict.fromkeys([*locked.values(),'guided512','guided0']))
    return locked,conditions


def derived():
    root = LAB.parent/'lab-110/repairs'
    dev = report(root,'dev')
    require(dev==json.loads((root/'summary.json').read_text()),'Review development evidence')
    return selection(dev)


if __name__=='__main__':
    locked,conditions = derived()
    with (HERE/'selection.py').open('x') as stream:
        stream.write('"""Locked before the first confirmation request. See lock.py."""\n')
        stream.write(f'LOCK = {locked!r}\nCONFIRM = {conditions!r}\n')
    with (HERE/'confirm.json').open('x') as stream:
        print(json.dumps(freeze('confirm'),indent=2),file=stream)
