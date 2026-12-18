"""Independent hand-written controls. Only the restricted worker runs synthetic repairs."""
import ast
import json
from pathlib import Path
from textwrap import indent
import unittest
from unittest.mock import patch

from quality import ista137 as bank


CONTROLS = {
    'orchard': ("""totals = {}
for d, v in rows:
    totals[d] = totals.get(d,0)+v
return [totals[d] for d in sorted(totals)]""",
    """old = [0]*(limit+1)
current = old
for value in values:
    old, current = current, [0]+[max(current[k],old[k-1]+value) for k in range(1,limit+1)]
return current[limit]"""),
    'dispatch': ("""totals = []
for slot, load in rows:
    while len(totals)<=slot:
        totals.append(0)
    totals[slot] += load
return totals""",
    """if not loads:
    return 0
for cap in range(max(loads),sum(loads)+1):
    shifts = 1
    total = 0
    for v in loads:
        if total+v>cap:
            shifts += 1
            total = 0
        total += v
    if shifts<=limit:
        return cap"""),
    'antenna': ("""votes = {}
for p, v in rows:
    votes[p] = votes.get(p,0)+v
return sorted(k for k in votes if votes[k]>0)""",
    """points = sorted(set(sites))
if len(points)<limit:
    return -1
if limit==1:
    return 0
for distance in range(points[-1]-points[0],0,-1):
    used = 1
    last = points[0]
    for point in points[1:]:
        if point-last>=distance:
            last = point
            used += 1
    if used>=limit:
        return distance"""),
    'ledger': ("""totals = []
last = None
for key, change in rows:
    if key!=last:
        totals.append(0)
    last = key
    totals[-1] += change
return totals""",
    """best = 0
for i in range(len(changes)):
    total = 0
    for j in range(i,len(changes)):
        total += changes[j]
        if total >= limit:
            if not best or j-i+1<best:
                best = j-i+1
            break
return best"""),
    'supplies': ("""items = []
for size, flag in rows:
    if flag and size not in items:
        items.append(size)
return sorted(items)""",
    """best = [0]+[target+1]*target
for n in range(1,target+1):
    for size in sizes:
        if size<=n:
            best[n] = min(best[n],1+best[n-size])
return -1 if best[target]>target else best[target]"""),
    'broadcast': ("""last = {}
for t, channel in rows:
    last[t] = channel
return [last[t] for t in sorted(last) if last[t]!=0]""",
    """counts = {}
start = 0
best = 0
for i, c in enumerate(channels):
    counts[c] = counts.get(c,0)+1
    while len(counts)>budget:
        old = channels[start]
        counts[old] -= 1
        if counts[old]==0:
            counts.pop(old)
        start += 1
    best = max(best,i-start+1)
return best""")
}


def repaired(case,job,mask):
    files = job['files'].copy()
    for i,module in enumerate((case.first,case.second)):
        if mask & (1<<i):
            path = job['targets'][i]
            text = f'def {module.signature}:\n'+indent(CONTROLS[case.name][i],'    ')+'\n'
            files[path] = files[path].replace(module.source,text)
    return files


class Verification(unittest.TestCase):
    def test_independent(self):
        for held in (False,True):
            for case,job,groups,visible in bank.verified(held).values():
                paths = job['targets']+job['context']
                self.assertEqual(len(paths),6)
                self.assertEqual(sorted(paths,key=job['prompt'].index),paths)
                self.assertEqual(len(job['files']),8)
                size = sum(len(job['files'][k].encode()) for k in paths)
                self.assertTrue(12000<=size<=18000)
                for path,source in job['files'].items():
                    if path.endswith('.py'):
                        ast.parse(source)
                self.assertEqual(len(visible),6)
                for group in (*groups,visible):
                    self.assertEqual(len(group),len({json.dumps(args) for args,_ in group}))
                raw = [{json.dumps(args[0]) for args,_ in group} for group in (groups[0],groups[2],visible)]
                raw.append({json.dumps(case.example[0])})
                self.assertEqual(sum(map(len,raw)),len(set.union(*raw)))
                self.assertEqual(len(raw[2]),6)

    def test_digest_and_scope(self):
        for held in (False,True):
            job = bank.tasks(held)[0]
            job['files'].clear()
            self.assertEqual(bank.verify(job['name'],job['files'],held)['passed'],0)
            with self.assertRaises(ValueError):
                bank.grade(job['name'],job['files'],held)
            with patch.object(bank,'freeze',return_value={}):
                with self.assertRaises(ValueError):
                    bank.tasks(held)

    @unittest.skipUnless(Path('/usr/bin/sandbox-exec').is_file(),'Restricted Mac grader required')
    def test_visible(self):
        for held in (False,True):
            for case,job,_,visible in bank.verified(held).values():
                for mask in range(4):
                    with self.subTest(name=case.name,mask=mask):
                        report = bank.verify(case.name,repaired(case,job,mask),held)
                        self.assertEqual(report['total'],6)
                        self.assertEqual(report['passed']==6,mask==3,report)
                        self.assertEqual(bool(report['feedback']),mask!=3)
                        if mask!=3:
                            self.assertTrue(any(report['feedback'].startswith(
                                f'process({rows!r}, {option}) expected {expected}, got ')
                                for (rows,option),expected in visible))

    @unittest.skipUnless(Path('/usr/bin/sandbox-exec').is_file(),'Restricted Mac grader required')
    def test_hidden(self):
        for held in (False,True):
            totals = bank.counts(held)
            for case,job,_,_ in bank.verified(held).values():
                for mask in range(4):
                    with self.subTest(name=case.name,mask=mask):
                        result = bank.grade(case.name,repaired(case,job,mask),held)
                        self.assertEqual(result['solved'],mask==3,result)
                        for key,required in zip(bank.PARTS,(1,2,3),strict=True):
                            item = result[key]
                            self.assertEqual(item['status'],'pass' if mask & required == required else 'wrong',result)
                            self.assertEqual(item['total'],totals[case.name][key])

    def test_feedback_separation(self):
        case,job,_,visible = next(iter(bank.verified().values()))
        def fake(name,source,checks):
            self.assertEqual(name,'process')
            self.assertEqual(checks[:6],visible)
            # The worker receives only the six visible callers, even in the equality probes.
            self.assertEqual({json.dumps(args) for args,_ in checks},
                             {json.dumps(args) for args,_ in visible})
            return ['pass' if expected==9 else 'wrong' for args,expected in checks]
        with patch.object(bank,'restricted',side_effect=fake) as sandbox:
            report = bank.verify(case.name,job['files'])
            sandbox.assert_called_once()
        self.assertEqual(report['feedback'],'process([[8, 6], [1, 6], [5, 10]], 2) expected 12, got 9.')
        with patch.object(bank,'restricted',return_value=['unsupported']*6):
            result = bank.verify(case.name,job['files'])
            self.assertEqual(result['passed'],0)
            self.assertNotIn('process(',result['feedback'])
