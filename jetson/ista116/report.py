"""Recheck prior expert kernels and the dense dispatch separately."""
import json
from pathlib import Path
import sys

from jetson.ista99 import report as paired
from jetson.ista101 import link
from jetson.ista103 import variant as iq3
from jetson.ista107 import variant as iq2
from jetson.ista116 import bundle, variant


def report(root, control=bundle.CONTROL, dense=(variant,)):
    receipt = (root/'qualification.txt').read_text().splitlines()
    for module in (link, iq3, iq2, *dense):
        if receipt.count(f'{module.GATE}  {module.NAME}.cuh') != 1:
            raise ValueError('Unqualified kernel header')
    return paired.report(root, control=control, gates=bundle.GATES, dense=dense[-1].MARKERS)


if __name__ == '__main__':
    print(json.dumps(report(Path(sys.argv[1])),indent=2))
