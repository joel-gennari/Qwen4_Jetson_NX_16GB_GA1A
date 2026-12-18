"""Independent controls for the preregistered follow-up projects."""
from pathlib import Path
from textwrap import indent
import unittest

from quality.ista135 import PARTS, grade, tasks


CONTROLS = {
    'stock_log': ("""out = []
n = 0
for x in changes:
    n += x
    if n < 0:
        n = 0
    out.append(n)
return out""",
    """low = False
hits = 0
for x in stock:
    if x < limit and not low:
        hits += 1
    low = x < limit
return hits"""),
    'relative_route': ("""result = []
for part in parts:
    if part == '..':
        if result:
            result.pop()
    elif part and part != '.':
        result.append(part)
return result""",
    """i = 0
while i < len(path) and i < len(dest) and path[i] == dest[i]:
    i += 1
return len(path[i:]) + len(dest[i:])"""),
    'race_times': ("""best = {}
for runner, time in attempts:
    best[runner] = min(best.get(runner, time), time)
return [[runner,best[runner]] for runner in sorted(best)]""",
    """ranked = {}
for runner, time in results:
    ranked.setdefault(time, []).append(runner)
if rank > len(ranked):
    return []
return sorted(ranked[sorted(ranked)[rank-1]])"""),
    'timecards': ("""return [stamps[i]-stamps[i-1] for i in range(1,len(stamps),2)]""",
    """start = 0
total = 0
best = 0
for i, x in enumerate(minutes):
    total += x
    while total > cap:
        total -= minutes[start]
        start += 1
    best = max(best, i-start+1)
return best""")}


class Held(unittest.TestCase):
    @unittest.skipUnless(Path('/usr/bin/sandbox-exec').is_file(), 'Restricted Mac grader required')
    def test_controls(self):
        self.assertTrue(set(CONTROLS).isdisjoint(j['name'] for j in tasks()))
        for job in tasks(held=True):
            for mask in range(4):
                with self.subTest(job=job['name'],mask=mask):
                    files = job['files'].copy()
                    for i,body in enumerate(CONTROLS[job['name']]):
                        name = PARTS[i]+'.py'
                        if mask & (1<<i):
                            files[name] = files[name].splitlines()[0]+'\n'+indent(body,'    ')+'\n'
                    result = grade(job['name'],files,held=True)
                    self.assertEqual(result['solved'],mask==3,result)
                    for key,required in zip(PARTS,(1,2,3),strict=True):
                        self.assertEqual(result[key]['status'],'pass' if mask & required == required else 'wrong')
