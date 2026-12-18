"""Independent handwritten fixes and negative controls for the separate confirmation."""
import ast
import json
from pathlib import Path
from textwrap import indent
import unittest

from quality.ista136 import PARTS, fresh, tasks


CONTROLS = {
    'helpdesk': ("""out = []
free = 0
for arrival, duration in sorted(rows, key=lambda pair: pair[0]):
    start = max(free, arrival)
    out.append(start-arrival)
    free = start+duration
return out""",
    """if not waits or percent == 0:
    return 0
return sorted(waits)[(len(waits)*percent-1)//100]"""),
    'ferry': ("""totals = {}
for group, count in rows:
    totals[group] = totals.get(group,0) + count
return list(totals.values())""",
    """seats = sorted(groups)
left = 0
right = len(seats)-1
trips = 0
while left <= right:
    if seats[right] > limit:
        return -1
    if left < right and seats[left]+seats[right] <= limit:
        left += 1
    right -= 1
    trips += 1
return trips"""),
}


class Fresh(unittest.TestCase):
    def test_separation_and_contract(self):
        prior = {j['name'] for held in (False,True) for j in tasks(held)}
        self.assertEqual([j['name'] for j in fresh.tasks()],list(CONTROLS))
        for job in fresh.tasks():
            self.assertNotIn(job['name'],prior)
            paths = job['targets'] + job['context']
            self.assertEqual(len(paths),6)
            self.assertEqual(sorted(paths,key=job['prompt'].index),paths)
            self.assertEqual(len(job['files']),8)
            self.assertGreater(len(job['files'][paths[4]]),4000)
            self.assertGreater(sum(len(job['files'][path]) for path in paths),12000)
            for path, content in job['files'].items():
                if path.endswith('.py'):
                    ast.parse(content)
            _,_,groups = fresh.verified()[job['name']]
            for group in groups:
                self.assertGreater(len(group),400)
                self.assertEqual(len(group),len({json.dumps(args) for args,_ in group}))
            raw = {json.dumps(args[0]) for args,_ in groups[0]}
            self.assertTrue(raw.isdisjoint(json.dumps(args[0]) for args,_ in groups[2]))
            job['files'].clear()
            with self.assertRaises(ValueError):
                fresh.grade(job['name'],job['files'])
        self.assertTrue(all(len(job['files'])==8 for job in fresh.tasks()))

    @unittest.skipUnless(Path('/usr/bin/sandbox-exec').is_file(), 'Restricted Mac grader required')
    def test_complete_and_partial_controls(self):
        totals = fresh.counts()
        for name,(case,job,_) in fresh.verified().items():
            for mask in range(4):
                with self.subTest(name=name,mask=mask):
                    files = job['files'].copy()
                    for i,module in enumerate((case.first,case.second)):
                        if mask & (1<<i):
                            path = job['targets'][i]
                            body = indent(CONTROLS[name][i],'    ')
                            text = f'def {module.signature}:\n{body}\n'
                            files[path] = files[path].replace(module.source,text)
                    result = fresh.grade(name,files)
                    self.assertEqual(result['solved'],mask==3,result)
                    for key,required in zip(PARTS,(1,2,3),strict=True):
                        passed = mask & required == required
                        row = result[key]
                        self.assertEqual(row['status'],'pass' if passed else 'wrong',result)
                        self.assertEqual(row['total'],totals[name][key])
                        self.assertEqual(row['passed']==row['total'],passed)
