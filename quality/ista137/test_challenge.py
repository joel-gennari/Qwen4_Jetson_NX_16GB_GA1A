"""Challenge controls are hand-written, then checked only through the Mac sandbox."""
import ast
from pathlib import Path
from textwrap import indent
import unittest

from quality.ista135.projects import digest
from quality.ista137 import challenge


CONTROLS = {
    'exchange': ("""prices = {}
for day,price in rows:
    if day not in prices or prices[day]>price:
        prices[day]=price
return [prices[d] for d in sorted(prices)]""",
    """free = 0
sold = 0
held = None
for p in prices:
    sale = held+p-fee if held is not None else 0
    held = max(held,free-p) if held is not None else free-p
    free = max(free,sold)
    sold = sale
return max(free,sold)"""),
    'packing': ("""sums = {}
for code,weight in rows:
    sums[code] = sums.get(code,0)+weight
return [sums[k] for k in sorted(sums) if sums[k]>0]""",
    """if any(w>limit for w in weights):
    return -1
states = {()}
for w in weights:
    if w==0:
        continue
    next_states = set()
    for state in states:
        next_states.add(tuple(sorted(state+(w,))))
        for i in range(len(state)):
            if state[i]+w<=limit:
                placed = list(state)
                placed[i] += w
                next_states.add(tuple(sorted(placed)))
    states = next_states
return min(len(state) for state in states)"""),
    'tollway': ("""gates = []
for fee,repeat in rows:
    gates.extend([fee]*repeat)
return gates""",
    """paid = [0]
discounted = [0]
for cost in costs:
    a = min(paid[-limit:])
    b = min(discounted[-limit:])
    paid.append(a+cost)
    discounted.append(min(a,b+cost))
return min(discounted[-limit:])""")
}


def files_for(case,job,mask):
    files = job['files'].copy()
    for i,module in enumerate((case.first,case.second)):
        if mask & (1<<i):
            path = job['targets'][i]
            text = f'def {module.signature}:\n'+indent(CONTROLS[case.name][i],'    ')+'\n'
            files[path] = files[path].replace(module.source,text)
    return files


class Challenge(unittest.TestCase):
    def test_frozen_inputs(self):
        for case,job,groups,visible in challenge.verified().values():
            paths = job['targets']+job['context']
            self.assertEqual(sorted(paths,key=job['prompt'].index),paths)
            self.assertTrue(12000<=sum(len(job['files'][k].encode()) for k in paths)<=18000)
            for path,text in job['files'].items():
                if path.endswith('.py'):
                    ast.parse(text)
            for group in (*groups,visible):
                self.assertEqual(len(group),len({digest(args) for args,_ in group}))
            self.assertEqual(len(visible),6)
            raw = [{digest(args[0]) for args,_ in group} for group in (groups[0],groups[2],visible)]
            raw.append({digest(case.example[0])})
            self.assertEqual(sum(map(len,raw)),len(set.union(*raw)))
            self.assertTrue(all(r not in case.alphabet and min(r)>=0 for r in challenge.EXTRA[case.name]))
            for rows,values in challenge.LONG[case.name]:
                self.assertEqual(case.first.fn(rows),list(values))

    @unittest.skipUnless(Path('/usr/bin/sandbox-exec').is_file(),'Restricted Mac grader required')
    def test_controls(self):
        totals = challenge.counts()
        for case,job,groups,visible in challenge.verified().values():
            for mask in range(4):
                with self.subTest(name=case.name,mask=mask):
                    files = files_for(case,job,mask)
                    result = challenge.grade(case.name,files)
                    self.assertEqual(result['solved'],mask==3,result)
                    for key,required in zip(challenge.PARTS,(1,2,3),strict=True):
                        item = result[key]
                        self.assertEqual(item['status'],'pass' if mask & required == required else 'wrong',result)
                        self.assertEqual(item['total'],totals[case.name][key])
                    subset = (groups[0][:1],groups[1][:1],visible)
                    check = challenge._grade((case,job,subset),files)['caller']
                    self.assertEqual(check['status'],'pass' if mask==3 else 'wrong',check)
