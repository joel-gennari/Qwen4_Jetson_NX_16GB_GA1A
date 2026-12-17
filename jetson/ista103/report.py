"""Require both fused gate paths on the new build and only the first on A."""
import json
from pathlib import Path
import sys

from jetson.ista101 import report as prior, link
from jetson.ista103 import bundle, variant


def report(root):
    return prior.report(root,bundle.CONTROL,bundle.GATES,(link,variant))


if __name__ == '__main__':
    print(json.dumps(report(Path(sys.argv[1])),indent=2))
