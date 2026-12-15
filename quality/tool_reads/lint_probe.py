"""Offline comparison on handwritten text. No candidate is imported or run."""
from collections import Counter
import json
from pathlib import Path
from statistics import median
import subprocess
import sys
import tempfile
import time

from ga1a_worker.recovery import _syntax

# Compare the current compile check with compile plus two diagnostics.
# Keep the candidate for further study only if it detects all eight name
# errors, preserves every clean example and takes <100 ms median per check.
CASES = {
    'name': (
        'def total(prices): return sum(price)',
        'def cost(n): return n * UNIT_COST',
        'def delivery(): return Address("local")',
        'def ids(rows): return [item.id for row in rows]',
        'def parse(s): return json.loads(s)',
        'def tax(net): return nett * 0.1  # noqa: F821',
        'stock = 9\ndef reserve():\n    stock -= 1\n    return stock',
        'start = 2\ndef shift():\n    start = start + 1\n    return start',
    ),
    'clean': (
        'def total(prices): return sum(prices)',
        'UNIT_COST = 19\ndef cost(n): return n * UNIT_COST',
        'def delivery(): return Address("local")\nclass Address(str): pass',
        'def ids(rows): return [row.id for row in rows]',
        'import json\ndef parse(s): return json.loads(s)',
        'stock = 9\ndef reserve():\n    global stock\n    stock -= 1\n    return stock',
    ),
    'syntax': ('def price(: pass', 'return 3'),
    'logic': (
        'def double(n): return n * 3',
        'def is_even(n): return n % 2 == 1',
        'def last(items): return items[0]',
        'def minimum(a, b): return max(a, b)',
    ),
}


def check(binary):
    args = [str(Path(binary).resolve())]
    counts = {}
    ms = []
    with tempfile.TemporaryDirectory() as cwd:
        def call(options, text=''):
            return subprocess.run(args + options, cwd=cwd, env={}, timeout=5, input=text,
                                  text=True, capture_output=True)
        version = call(['--version'])
        if version.returncode or version.stdout.strip() != 'ruff 0.14.10':
            raise ValueError('Expected Ruff 0.14.10')
        for kind, cases in CASES.items():
            tally = Counter()
            for text in cases:
                if not _syntax(text):
                    tally['syntax_rejected'] += 1
                    continue
                start = time.perf_counter()
                result = call(['check', '--isolated', '--no-cache', '--no-fix', '--ignore-noqa',
                               '--target-version', 'py310', '--select', 'F821,F823',
                               '--output-format', 'json', '-'], text)
                ms.append(1000 * (time.perf_counter() - start))
                diagnostics = json.loads(result.stdout)
                if (result.returncode != int(bool(diagnostics)) or
                        any(d['code'] not in {'F821','F823'} for d in diagnostics)):
                    raise ValueError('Unexpected diagnostic or tool error')
                tally['lint_rejected' if diagnostics else 'passed'] += 1
            counts[kind] = dict(tally)
    return dict(cases=counts, calls=len(ms), median_ms=round(median(ms), 3))


if __name__ == '__main__':
    print(json.dumps(check(sys.argv[1]), indent=2))
