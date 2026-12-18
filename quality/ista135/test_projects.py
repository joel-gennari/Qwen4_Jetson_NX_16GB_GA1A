"""Exercise authored positive and partial controls, never import an edited module."""
import json
from pathlib import Path
from textwrap import indent
import unittest

from quality.ista135 import BANK, PARTS, counts, grade, tasks


# Separate implementations from the oracle functions used to generate expectations.
CONTROLS = {
    'seat_queue': ("""held = set()
for item in events:
    if item > 0:
        held.add(item)
    else:
        held.discard(-item)
return sorted(held)""",
    """start = 1
for seat in seats:
    if seat - start >= width:
        break
    start = seat + 1
return start"""),
    'sensor_noise': ("""result = []
for i in range(1, len(readings)):
    if readings[i] == readings[i-1] and (i < 2 or readings[i] != readings[i-2]):
        result.append(readings[i])
return result""",
    """best = -1
score = 0
for i in range(1, len(levels)-1):
    margin = levels[i] - max(levels[i-1], levels[i+1])
    if margin > score:
        best = i
        score = margin
return best"""),
    'bundle_sales': ("""balance = {}
for p, delta in lines:
    balance[p] = balance.get(p, 0) + delta
return [p for p in sorted(balance) for i in range(balance[p])]""",
    """return sum(prices) - sum(sorted(prices, reverse=True)[size-1::size])"""),
    'clock_batch': ("""busy = set()
for a, b in windows:
    while a != b:
        busy.add(a)
        a = (a + 1) % 24
return sorted(busy)""",
    """run = 0
best = 0
for i in range(48):
    run = 0 if i % 24 in hours else run + 1
    best = max(run, best)
return min(24, best)"""),
    'wire_fields': ("""out = []
field = ''
quoted = False
for c in raw:
    if quoted:
        field += c
        quoted = False
    elif c == '!':
        quoted = True
    elif c == '|':
        out.append(field)
        field = ''
    else:
        field += c
return out + [field + ('!' if quoted else '')]""",
    """return max([p for p in parts if p], key=parts.count, default='')"""),
    'robot_path': ("""steps = []
for command in commands:
    mult = -1 if command[0] == 'L' else 1
    steps.extend([mult] * int(command[1:]))
return steps""",
    """at = 0
seen = {0}
for i, step in enumerate(moves, 1):
    at = (at + step) % size
    if at in seen:
        return i
    seen.add(at)
return -1""")
}


class TestProjects(unittest.TestCase):
    def test_requests(self):
        bank = tasks()
        self.assertEqual(len(bank), 6)
        self.assertEqual([j['name'] for j in bank], list(CONTROLS))
        for job in bank:
            self.assertEqual(set(job), {'name', 'files', 'prompt'})
            self.assertEqual(list(job['files']), [part+'.py' for part in PARTS])
            self.assertEqual(job['prompt'].count('Checked example:'), 1)
            self.assertLess(len(json.dumps(job)), 1500)
            job['files'].clear()
        self.assertEqual(len(tasks()[0]['files']), 3)

    def test_independent(self):
        for name, (_, _, _, checks) in BANK.items():
            with self.subTest(name=name):
                for group in checks:
                    self.assertEqual(len(group), len({json.dumps(x) for x, _ in group}))
                    self.assertGreater(len(group), 400)
                first = {json.dumps(x[0]) for x, _ in checks[0]}
                self.assertFalse(first.intersection(json.dumps(x[0]) for x, _ in checks[2]))

    def test_file_boundary(self):
        job = tasks()[0]
        for change in ({'caller.py': ''}, {'extra.py': ''}):
            with self.assertRaises(ValueError):
                grade(job['name'], job['files'] | change)
        result = grade(job['name'], job['files'] | {'first.py': 'pass', 'second.py': ''})
        self.assertFalse(result['solved'])
        self.assertEqual(result['first']['status'], 'format')
        self.assertEqual(result['caller']['status'], 'incomplete')

    @unittest.skipUnless(Path('/usr/bin/sandbox-exec').is_file(), 'Restricted Mac grader')
    def test_both_edits_required(self):
        totals = counts()
        for job in tasks():
            name = job['name']
            for mask in range(4):
                with self.subTest(name=name, mask=mask):
                    files = job['files'].copy()
                    for i, body in enumerate(CONTROLS[name]):
                        if mask & (1 << i):
                            key = PARTS[i]+'.py'
                            files[key] = files[key].splitlines()[0]+'\n'+indent(body, '    ')+'\n'
                    result = grade(name, files)
                    self.assertEqual(result['solved'], mask == 3, result)
                    for part, required in zip(PARTS, (1, 2, 3), strict=True):
                        row = result[part]
                        correct = mask & required == required
                        self.assertEqual(row['total'], totals[name][part])
                        self.assertEqual(row['status'], 'pass' if correct else 'wrong', result)
                        self.assertEqual(row['passed'] == row['total'], correct, result)
