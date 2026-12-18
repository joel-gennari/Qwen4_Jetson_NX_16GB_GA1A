"""Post-hoc equivalence check on one reviewed set operation. No score changes."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from jetson.ista133.grade import cases
from jetson.ista133.report import ROOT
from quality.repair62.evaluate import check


def diagnostic(text):
    old = json.loads((ROOT/'grades.json').read_text())['quality']
    original, = [row for row in old if row['name'] == 'migration_order']
    if sha256(text.encode()).hexdigest() != original['sha256'] or text.count('.issubset(done)') != 1:
        raise ValueError('Only the inspected Round 133 answer is eligible')
    # In this exact function both operands of the nonempty check are Python
    # sets. The sandbox supports their comparison operator but not the method.
    alternate = text.replace('need.issubset(done)', '(need <= done)')
    if alternate == text:
        raise ValueError('Recheck diagnostic')
    result = check(cases()[original['name']], dict(answer=alternate,finish='stop'), islower_check=True)
    return dict(original_sha256=original['sha256'], equivalent_sha256=sha256(alternate.encode()).hexdigest(),
                counted=False, diagnostic=result)


if __name__ == '__main__':
    print(json.dumps(diagnostic(Path(sys.argv[1]).read_text()), indent=2))
