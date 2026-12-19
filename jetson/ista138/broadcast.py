"""Post-hoc check for a rejected exception guard on two manually reviewed synthetic pairs."""
import json
from pathlib import Path
import sys

from jetson.ista138 import bundle, report, review
from quality import ista137
from quality.ista110.report import require
from quality.ista137 import expanded

GUARD = '    if budget < 0:\n        raise ValueError("negative budget")\n'


def check(base, label):
    # Pin to the published replies reviewed for this diagnostic. Keep the same restricted worker.
    rows, _ = report.measured(report.ROOT, label)
    rows = [r for r in rows if r['name'] == 'broadcast']
    _, job, checks, _ = ista137.verified(True)['broadcast']
    require(all(args[1] >= 0 for group in checks[1:] for args, _ in group)
            and all(args[1] >= 0 for args, _ in expanded.grid(ista137.verified(True)['broadcast'],
                                                               expanded.EXTRA['broadcast'])),
            'Negative budget in diagnostic')
    calls = []
    for row in rows:
        reply = (base/label/f"{row['index']:02}.private").read_text()
        require(bundle.digest(reply) == row['sha256'], 'Changed reply')
        calls.append((row, reply))
    with bundle.fixture(job) as ws:
        _, status, files = review.inspect_pair(ws, job, calls, False)
    target = job['targets'][1]
    require(status == 'applied' and files[target].count(GUARD) == 1, 'Unexpected broadcast edit')
    files[target] = files[target].replace(GUARD, '')
    visible = expanded.verify('broadcast', files)
    visible.pop('feedback')
    return dict(answers=[row['sha256'] for row in rows], visible=visible,
                result=ista137.grade('broadcast', files, held=True))


if __name__ == '__main__':
    print(json.dumps({s:check(Path(sys.argv[1]), s) for s in ('qwen4512', 'qwen42048')}, indent=2))
