"""Only staged in the private isolated bundle. Grades are checked on the Mac."""
from contextlib import redirect_stdout
import json
from pathlib import Path
import sys

import inference


if __name__ == '__main__':
    root = Path(sys.argv[1])
    jobs = json.loads((root/'jobs.json').read_text())
    if (sys.argv[2:] == ['--smoke']) != ([job['id'] for job in jobs] == ['stamp']):
        raise ValueError('Unexpected trial mode')
    with (root/'rows.jsonl').open('x') as rows, redirect_stdout(rows):
        inference.main(root)
    print(json.dumps(dict(ok=True, smoke_passed=True)))
