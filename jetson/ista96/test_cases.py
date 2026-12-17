"""Independent implementations check the hidden oracles and public examples."""
from textwrap import indent
import unittest

from jetson.ista96.repairs import CASES
from quality.repair62.evaluate import check

REFERENCES = {
    'open_drawers': 'return sum(x == max(xs[i:]) for i, x in enumerate(xs))',
    'balanced': '''seen = {0: 0}
best = net = 0
for i, v in enumerate(xs, 1):
    net += 1 if v else -2
    seen.setdefault(net, i)
    best = max(best, i - seen[net])
return best''',
    'orbit': '''if not xs:
    return 0
seen = {}
i = 0
while i not in seen:
    seen[i] = len(seen)
    i = (i + xs[i]) % len(xs)
return len(seen) - seen[i]''',
    'coupons': '''a = b = 0
for i, v in enumerate(xs):
    a, b = b, min(b + v, a + max(xs[i-1], v)) if i else v
return b''',
    'ring': '''run = longest = 0
for x in xs + xs:
    run = 0 if x else run + 1
    longest = max(longest, run)
return min(len(xs), longest)''',
    'prepaid': '''need = 0
for v in reversed(xs):
    need = max(0, need-v)
return need''',
    'crossing': '''total = 0
for j, x in enumerate(xs):
    for y in xs[:j]:
        total += xs[j+1:].count(2*x-y)
return total''',
    'delays': '''out = [0]*len(xs)
stack = []
for i, x in enumerate(xs):
    while stack and xs[stack[-1]] > x:
        j = stack.pop()
        out[j] = i-j
    stack.append(i)
return out''',
    'turns': '''ds = [x > y for x, y in zip(xs, xs[1:]) if x != y]
return sum(x != y for x, y in zip(ds, ds[1:]))''',
    'history': '''out = []
for x in reversed(xs):
    if x not in out and xs.count(x) > 1:
        out.append(x)
return out[::-1]''',
    'dip': 'return max([0]+[max(xs[:i+1])-x for i,x in enumerate(xs)])',
    'odd_sums': '''parity = count = 0
bins = [1, 0]
for x in xs:
    parity = (parity+x)%2
    count += bins[1-parity]
    bins[parity] += 1
return count''',
}


class Bank(unittest.TestCase):
    def test_references(self):
        self.assertEqual(len(CASES), 12)
        for c in CASES:
            with self.subTest(case=c.name):
                self.assertGreater(min(len(c.checks), len(c.caller_checks)), 30)
                row = dict(finish='stop', answer=c.signature+'\n'+indent(REFERENCES[c.name], '    '))
                result = check(c, row, islower_check=True)
                self.assertTrue(result['solved'], result)
                self.assertNotIn(c.example, c.caller_checks)
