"""Apply identical parity, timing and rejection rules to the tensor core replay."""
import json
from pathlib import Path
import sys

from bundle import MODES
from ista117.report import report


def result(root):
    outcome = report(root)
    outcome['settings'] = MODES[outcome['winner']-1]
    return outcome


if __name__ == '__main__':
    print(json.dumps(result(Path(sys.argv[1])), indent=2))
