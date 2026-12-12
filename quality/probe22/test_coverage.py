import json
from pathlib import Path
import unittest
from quality.probe22 import coverage as c, sweep


class CoverageTests(unittest.TestCase):
    def test_inputs_disjoint(self):
        self.assertEqual(len(c.BANK),12)
        for t,r in zip(c.TASKS,sweep.RULES):
            for fn,extra in zip(t[2:4],sweep.probes(t,r)):
                cases = fn[4]+fn[5]+extra
                self.assertEqual(len(cases),len({str(x) for x,y in cases}))
                self.assertTrue(all(type(y)==int for x,y in cases))
            for (args,expected) in t[4][2]+t[4][3]:
                self.assertEqual(expected,r[-1](r[0](*args)))

    def test_selection(self):
        good = dict(checks=['pass']*4+['wrong'])
        bad = dict(checks=['pass']*3+['wrong','secret'])
        row = dict(name=c.TASKS[0][0],results=[good,bad,good])
        self.assertEqual(c.targets(row,2),[])
        self.assertEqual(c.targets(row,4),[1])
        job, = c.jobs([row],{row['name']:['unused','source']})
        self.assertIn('(wrong)',job['text'])
        self.assertNotIn('secret',job['text'])
        self.assertNotIn('unused',job['text'])
        row['results'][2] = dict(checks=['wrong','pass'])
        self.assertEqual(c.targets(row,2),[0,1])

    def test_replay(self):
        out = Path('results/2026-12-13/lab-22')
        self.assertEqual(c.summary(out),json.loads((out/'coverage.json').read_text()))
        self.assertEqual(sweep.summarize(out),json.loads((out/'sweep.json').read_text()))
