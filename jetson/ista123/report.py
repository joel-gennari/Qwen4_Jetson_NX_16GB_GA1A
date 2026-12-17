"""Require both dense paths and the paired expert receipt."""
from pathlib import Path
import json
import sys
from jetson.ista99 import report as paired
from jetson.ista101 import link
from jetson.ista103 import variant as iq3
from jetson.ista107 import variant as iq2
from jetson.ista116 import variant as q8
from jetson.ista120 import variant as iq4
from jetson.ista123 import bundle, variant


def report(root, trial=bundle, configs=(variant,)):
    receipt = (root/'qualification.txt').read_text().splitlines()
    for module in (link, iq3, iq2, q8, iq4, *configs):
        if receipt.count(f'{module.GATE}  {module.NAME}.cuh') != 1:
            raise ValueError('Unqualified kernel header')
    return paired.report(root, control=trial.CONTROL, gates=trial.GATES,
                         dense=bundle.MARKERS, downs=configs[-1].DOWNS)


if __name__=='__main__':
    print(json.dumps(report(Path(sys.argv[1])),indent=2))
