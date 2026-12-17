"""Require all four dense specializations and both expert additions."""
from pathlib import Path
import json
import sys
from jetson.ista123 import report as previous, variant as down
from jetson.ista124 import bundle, variant


def report(root):
    return previous.report(root, bundle, (down,variant))


if __name__=='__main__':
    print(json.dumps(report(Path(sys.argv[1])),indent=2))
