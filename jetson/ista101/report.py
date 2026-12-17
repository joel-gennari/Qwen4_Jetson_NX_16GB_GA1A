"""Use the Round 99 acceptance rules with the previous winner on side A."""
import json
from pathlib import Path
import sys

from jetson.ista99 import report as previous
from jetson.ista101 import bundle, link


def report(root, control=bundle.CONTROL, gates=bundle.GATES, headers=(link,)):
    receipt = (root/'qualification.txt').read_text().splitlines()
    for module in headers:
        if receipt.count(f'{module.GATE}  {module.NAME}.cuh') != 1:
            raise ValueError('Unqualified gate header')
    return previous.report(root,control=control,gates=gates)


if __name__ == '__main__':
    print(json.dumps(report(Path(sys.argv[1])),indent=2))
