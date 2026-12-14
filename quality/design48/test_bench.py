"""Offline integrity checks for blinded measurements and solver request reconstruction."""
from collections import Counter
import json
from pathlib import Path
import unittest

from quality.design48 import bench, open_tasks, selector
from quality.design48.cases import CASES
from quality.design48.candidate import revised
from chat import specialists


OUT = Path(__file__).resolve().parents[2]/'results/2026-12-14/lab-48'


class Frozen(unittest.TestCase):
    def test_prompts(self):
        for split in ('dev','confirm'):
            rows = json.loads((OUT/(split+'.json')).read_text())['rows']
            requests = [(job['id'],a,t,b) for job in bench.jobs(split) for a,t,b in job['requests']]
            self.assertEqual(len(requests),36)
            self.assertEqual(len(rows),len(requests))
            for (key,arm,text,budget),row in zip(requests,rows):
                self.assertEqual((row['id'],row['arm'],row['prompt_sha256'],row['budget']),
                                 (key,arm,bench.digest(text),budget))
                self.assertEqual(row['passed'],not row['failures'] and row['finish']=='stop')
                self.assertTrue(row['thought'] and row['cache_n']==0 and row['route']=='coding')
                case = next(c for c in CASES if c['id']==key)
                self.assertTrue(text.startswith(case['question']))
                self.assertIn(row['route_after'], (case['skill'],'direct'))

    def test_live_profiles(self):
        for case in CASES:
            skill = specialists.select(case['question'])
            if skill:
                self.assertEqual(skill['key'],case['skill'])
                expected = (revised('frontend') if case['skill']=='frontend'
                            else bench.RELEASED['profiles'][case['skill']])
                self.assertEqual(skill['guidance'],expected)

    def test_balanced_open(self):
        self.assertEqual(len(open_tasks.jobs()),6)
        for i in range(3):
            self.assertEqual(Counter(j['requests'][i][0] for j in open_tasks.jobs()),
                             Counter(direct=2,general=2,released=2))

    def test_selector_menus(self):
        jobs=selector.jobs()
        self.assertEqual(len(jobs),50)
        for j in jobs:
            a,b = [text.splitlines() for _, text, _ in j['requests']]
            self.assertEqual(a[1:5],list(reversed(b[1:5])))
            self.assertEqual(a[5:],b[5:])
