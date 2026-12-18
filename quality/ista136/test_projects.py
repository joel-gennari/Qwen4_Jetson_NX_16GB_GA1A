"""Check frozen fixtures and hand-written alternatives before live evaluation."""
import ast
import json
from pathlib import Path
from textwrap import indent
import unittest

from quality.ista136 import PARTS, _extract, counts, grade, tasks, verified


# Independent positive controls. Compare each one-sided fix with a complete one.
CONTROLS = {
    'freight': ("""latest = {}
for key, rev, value in rows:
    if key not in latest or latest[key][0] <= rev:
        latest[key] = [rev, value]
return [latest[key][1] for key in sorted(latest)]""",
    """return sum((max(0, w-allowance)+4)//5 for w in weights)"""),
    'outages': ("""intervals = []
for a,b in sorted(rows):
    if a == b:
        continue
    if intervals and a <= intervals[-1][1]:
        intervals[-1][1] = max(intervals[-1][1], b)
    else:
        intervals.append([a,b])
return [b-a for a,b in intervals]""",
    """points = 0
for n in lengths:
    excess = max(0,n-grace)
    points += min(2,excess)+max(0,excess-2)*3
return points"""),
    'royalties': ("""totals = {}
for key, delta in rows:
    totals[key] = totals.get(key,0)+delta
return [totals[key] for key in sorted(totals) if totals[key]>0]""",
    """paid = 0
for n in totals:
    dollars, fraction = divmod(n*percent,100)
    paid += dollars + (fraction >= 50)
return paid"""),
    'courier': ("""x = y = 0
result = []
for a,b in rows+[[0,0]]:
    n = abs(a-x)+abs(b-y)
    if n:
        result.append(n)
    x,y = a,b
return result""",
    """days = 0
used = 0
for leg in legs:
    if not used or used+leg > limit:
        days += 1
        used = 0
    used += leg
return days"""),
    'metering': ("""observed = {}
for key, value in rows:
    observed[key] = value
previous = None
deltas = []
for minute in sorted(observed):
    current = observed[minute]
    if previous is not None:
        delta = current - previous
        deltas.append(delta+100 if delta < 0 else delta)
    previous = current
return deltas""",
    """best = 0
for i in range(len(deltas)-width+1):
    best = max(best,sum(deltas[i:i+width]))
return best"""),
    'invoices': ("""open_amounts = []
for kind,amount in rows:
    if kind == 1:
        open_amounts.append(amount)
    while kind == 2 and amount and open_amounts:
        paid = min(amount,open_amounts[0])
        open_amounts[0] -= paid
        amount -= paid
        if not open_amounts[0]:
            open_amounts.pop(0)
return open_amounts""",
    """return sum(max(minimum,(n+9)//10) for n in balances)""")
}


class Projects(unittest.TestCase):
    def test_templates(self):
        names = set()
        for held in (False,True):
            for job in tasks(held):
                name = job['name']
                self.assertNotIn(name,names)
                names.add(name)
                self.assertEqual(set(job),{'name','prompt','targets','context','files'})
                self.assertEqual(len(job['files']),8)
                paths = job['targets'] + job['context']
                self.assertEqual(len(set(paths)),6)
                self.assertEqual(sorted(paths,key=job['prompt'].index),paths)
                self.assertGreater(sum(len(job['files'][k]) for k in paths),12000)
                self.assertGreater(len(job['files'][paths[4]]),4000)
                for k,text in job['files'].items():
                    if k.endswith('.py'):
                        ast.parse(text)
                job['files'].clear()
                job['targets'].clear()
            self.assertEqual(len(tasks(held)),2 if held else 4)
            self.assertEqual(len(tasks(held)[0]['files']),8)
        self.assertEqual(names,set(CONTROLS))

    def test_independence(self):
        for held in (False,True):
            for case,job,checks in verified(held).values():
                for group in checks:
                    self.assertGreater(len(group),400)
                    self.assertEqual(len(group),len({json.dumps(args) for args,_ in group}))
                first = {json.dumps(args[0]) for args,_ in checks[0]}
                self.assertTrue(first.isdisjoint(json.dumps(args[0]) for args,_ in checks[2]))
                (raw,option),expected = checks[2][0]
                self.assertIn(f'{expected} from process({raw!r}, {option})',job['prompt'])

    def test_reject_out_of_scope(self):
        job = tasks()[0]
        files = job['files']
        name = job['name']
        key = job['targets'][0]
        for path in [*job['context'],'another.py']:
            with self.assertRaises(ValueError):
                grade(name,files|{path:'changed'})
        module = verified(False)[name][0].first
        original = files[key]
        extracted, _ = _extract(module,original,original)
        self.assertEqual(extracted,module.source.rstrip())
        for changed in ('# changed prefix\n'+original,original+'# changed suffix\n'):
            self.assertEqual(_extract(module,original,changed),(None,'scope'))
        for body in ('def renamed(rows): return []','def latest_weights(rows, flag): return []',
                     module.source+'\nUNRELATED = 3', '@other\n'+module.source, 'return []'):
            changed = original.replace(module.source,body+'\n')
            self.assertEqual(_extract(module,original,changed),(None,'format'))

    @unittest.skipUnless(Path('/usr/bin/sandbox-exec').is_file(), 'Restricted Mac grader required')
    def test_mutation(self):
        case,job,_ = verified(False)['freight']
        files = job['files'].copy()
        key = job['targets'][0]
        mutation = 'def latest_weights(rows):\n    rows.clear()\n    return []\n'
        files[key] = files[key].replace(case.first.source,mutation)
        result = grade(job['name'],files)
        self.assertFalse(result['solved'])
        self.assertEqual(result['first']['status'],'mutated')
        self.assertEqual(result['caller']['status'],'mutated')

    @unittest.skipUnless(Path('/usr/bin/sandbox-exec').is_file(), 'Restricted Mac grader required')
    def test_controls(self):
        for held in (False,True):
            totals = counts(held)
            for name,(case,job,checks) in verified(held).items():
                for mask in range(4):
                    with self.subTest(name=name,mask=mask):
                        files = job['files'].copy()
                        for i,module in enumerate((case.first,case.second)):
                            if mask & (1<<i):
                                path = job['targets'][i]
                                body = indent(CONTROLS[name][i],'    ')
                                text = f'def {module.signature}:\n{body}\n'
                                files[path] = files[path].replace(module.source,text)
                        result = grade(name,files,held)
                        self.assertEqual(result['solved'],mask==3,result)
                        for key,required in zip(PARTS,(1,2,3),strict=True):
                            passed = mask & required == required
                            row = result[key]
                            self.assertEqual(row['status'],'pass' if passed else 'wrong',result)
                            self.assertEqual(row['total'],totals[name][key])
                            self.assertEqual(row['passed']==row['total'],passed)
