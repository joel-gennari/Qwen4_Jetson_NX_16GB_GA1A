"""Use only answers already reviewed for this task and exact output hash."""
import json
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

from jetson.ista146 import review as previous
from jetson.ista147.report import PATH,reviewed


def known():
    grades = {}
    for path in [PATH,PATH.with_name('five.json')]:
        for key,solved in reviewed(json.loads(path.read_text())['additional']).items():
            if grades.setdefault(key,solved)!=solved:
                raise ValueError('Conflicting prior grade')
    return grades


if __name__ == '__main__':
    grades = known()
    with tempfile.TemporaryDirectory() as home, patch.dict(os.environ, HOME=home, USERPROFILE=home), \
            patch.object(previous,'known',return_value=grades):
        previous.review(Path(sys.argv[1]),*sys.argv[2:])
