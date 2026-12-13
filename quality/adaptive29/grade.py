"""Only for manually reviewed synthetic answers and partners on the Mac."""
import json
from pathlib import Path
import sys
from unittest.mock import patch

from quality.adaptive29.cases import BANK
from quality.adaptive29.report import verify
from quality.direct25.grade import collect


def grade(reviewed, output, prior=None):
    with patch('quality.direct25.grade.BANK', BANK):
        data = collect(reviewed, prior)
    verify(data, 'history' if prior else 'fresh')
    with output.open('x') as stream:
        header = json.dumps({k:v for k,v in data.items() if k != 'rows'}, indent=2)
        body = ',\n'.join('    ' + json.dumps(row) for row in data['rows'])
        print(header[:-2] + ',\n  "rows": [\n' + body + '\n  ]\n}', file=stream)


if __name__ == '__main__':
    grade(*map(Path, sys.argv[1:]))
