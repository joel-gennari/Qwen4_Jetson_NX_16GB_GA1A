"""Reuse reviewed SHA-bound outcomes and review any novel synthetic answers locally."""
import json
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

from jetson.ista146 import review as previous


def known():
    grades = previous.known()
    for name in ('mixed','capacity'):
        data = json.loads((previous.ROOT.parent/'lab-146'/f'{name}.json').read_text())
        for row in data['additional']:
            grades[row['name'],row['sha256']] = row['solved']
    return grades


if __name__ == '__main__':
    grades = known()
    with tempfile.TemporaryDirectory() as home, patch.dict(os.environ, HOME=home, USERPROFILE=home), \
            patch.object(previous,'known',return_value=grades):
        previous.review(Path(sys.argv[1]),*sys.argv[2:])
