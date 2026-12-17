from pathlib import Path
import unittest

from quality.ista113.test_branches import disjoint, references
from quality.ista114.repairs import CASES, PROBES
from quality.repair62.evaluate import check

SOLUTIONS = {
    'slot_ids': """    owners = [None]*count
    until = [0]*count
    result = []
    for t, u, life in events:
        for i in range(count):
            if until[i] <= t:
                owners[i] = None
        if u in owners:
            i = owners.index(u)
        elif None in owners:
            i = owners.index(None)
        else:
            result.append(-1)
            continue
        owners[i] = u
        until[i] = t + life
        result.append(i)
    return result""",
    'edit_log': """    letters = []
    n = 0
    for op in commands:
        if op == '<':
            n = max(0, n-1)
        elif op == '>':
            n = min(len(letters), n+1)
        else:
            letters = letters[:n]+[op]
            n += 1
    return [''.join(letters[:n]), len(letters)-n]""",
    'choose_jobs': """    best = (0, 0, [])
    for m in range(1 << len(jobs)):
        ids = [i for i in range(len(jobs)) if m & (1<<i)]
        rows = sorted(jobs[i] for i in ids)
        if all(a[1] <= b[0] for a, b in zip(rows, rows[1:])):
            best = min(best, (-sum(j[2] for j in rows), len(ids), ids))
    return best[2]""",
    'rewrite': """    text = ''.join(tokens)
    i = 0
    out = ''
    while i < len(text):
        for key, value in [('abb', 'ab'), ('ba', ''), ('ab', 'x'), (text[i], text[i])]:
            if text.startswith(key, i):
                out += value
                i += len(key)
                break
    return out""",
    'standings': """    points = {}
    for k, v in scores:
        points[k] = max(points.get(k, v), v)
    order = sorted([[-v, k] for k, v in points.items()])
    result = []
    for i, row in enumerate(order):
        if not i or row[0] != order[i-1][0]:
            rank = i+1
        if rank <= limit:
            result.append([rank, row[1]])
    return result""",
    'rain_units': """    return sum(min(max(heights[:i+1]), max(heights[i:])) - h
               for i, h in enumerate(heights))""",
}


class Repairs(unittest.TestCase):
    def test_disjoint(self):
        disjoint(self, CASES, PROBES)
        self.assertEqual(len(CASES), 6)

    @unittest.skipUnless(Path('/usr/bin/sandbox-exec').is_file(), 'Restricted Mac grader')
    def test_banks(self):
        references(self, CASES, PROBES, SOLUTIONS)
        for case in CASES:
            with self.subTest(case=case.id):
                src = case.signature + '\n' + SOLUTIONS[case.id]
                self.assertTrue(check(case, dict(finish='stop', answer=src))['solved'])
                broken = check(case, dict(finish='stop', answer=case.broken))
                self.assertTrue(broken['example'])
                for bank in ('unit', 'caller'):
                    self.assertGreater(broken[bank]['wrong'], 0)

    def test_only_public_inputs_on_device(self):
        from tempfile import TemporaryDirectory
        from quality.ista110.bundle import build, verified
        from quality.ista110.plan import schedule
        import json
        cases, arms = verified('branch')
        self.assertEqual(tuple(arms), ('direct', 'focused0', 'guided512'))
        with TemporaryDirectory() as d:
            out = Path(d) / 'trial'
            build(out, 'branch')
            self.assertEqual(json.loads((out/'tasks.json').read_text()), schedule(cases, arms))
            self.assertEqual({p.name for p in out.iterdir()},
                             {'client.py', 'control.sha256', 'inputs.sha256', 'run', 'runtime.sha256',
                              'tasks.json', 'trial.py', 'verify.py', 'weights.sha256'})

    def test_summary(self):
        import json
        from quality.ista113.replay import ROOT, evaluate
        path = ROOT/'lab-114'
        result = evaluate(json.loads((path/'screens.json').read_text()), [(114, 'branch', 'focused0')], PROBES)
        self.assertEqual(result, json.loads((path/'summary.json').read_text()))
        for model in result.values():
            self.assertEqual(model['three']['selected'], model['eager']['selected'])
            self.assertEqual(sum(model['eager']['calls'].values()), 18)
