"""Require all prior fused gate paths, plus IQ2_S on B."""
import json
from pathlib import Path
import sys

from jetson.ista101 import report as prior, link
from jetson.ista103 import variant as iq3
from jetson.ista107 import bundle, variant


def report(root):
    return prior.report(root,bundle.CONTROL,bundle.GATES,(link,iq3,variant))


if __name__ == '__main__':
    print(json.dumps(report(Path(sys.argv[1])),indent=2))
