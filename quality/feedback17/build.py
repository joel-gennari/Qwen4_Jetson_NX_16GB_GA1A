"""Mac only. Compile the existing hand-written alternatives with new public examples."""
import json
from pathlib import Path
import sys
from unittest.mock import patch

from examples import EXAMPLES

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'repairs'))
import freeze


def build():
    # The existing generator requires a unique winner. Use the original checks
    # after the example to verify that it never excludes the independent winner.
    cases = {k: [EXAMPLES[k], *v] for k, v in freeze.CASES.items()}
    with patch.object(freeze, 'CASES', cases):
        trials = freeze.freeze()
    original = json.loads((ROOT/'repairs/key.json').read_text())
    viable = {}
    for k, results in trials.items():
        for code, failures in results.items():
            if [i - 1 for i in failures if i > 1] != original[k][code]:
                raise ValueError('Original outcomes changed')
        # Selection uses only pass/fail on the first (public) example.
        viable[k] = sorted(code for code, misses in results.items() if 1 not in misses)
    print({k:len(v) for k,v in viable.items()},file=sys.stderr)
    if min(map(len, viable.values())) < 2:
        raise ValueError('Example reveals solution')
    return viable


if __name__ == '__main__':
    print(json.dumps(build(), sort_keys=True, indent=2))
