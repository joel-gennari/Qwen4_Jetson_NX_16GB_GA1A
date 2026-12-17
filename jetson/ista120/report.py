"""Require both dense specializations and every previous expert path."""
from pathlib import Path
import json
import sys
from jetson.ista116 import report as previous, variant as q8
from jetson.ista120 import bundle, variant


def report(root):
    return previous.report(root, control=bundle.CONTROL, dense=(q8, variant))


if __name__ == '__main__':
    print(json.dumps(report(Path(sys.argv[1])),indent=2))
