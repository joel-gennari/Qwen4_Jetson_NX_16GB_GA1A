import unittest
from unittest.mock import patch

from quality.decomp45.extra import controls
from quality.decomp45.review import requests, cumulative
from quality.decomp45.tasks import TASKS


class Followup(unittest.TestCase):
    def test_matched(self):
        pairs = controls()
        self.assertEqual(len(pairs), 8)
        self.assertEqual(''.join(p['requests'][0][0] for p in pairs),'FGGFFGGF')
        for job in pairs:
            f,g = sorted(job['requests'])
            self.assertTrue(g[1].startswith(f[1]))
            self.assertEqual(f[2],g[2])

    def test_blind_review(self):
        answers = [(dict(id=t['id'], arm='C', stage='answer', finish='stop'),'candidate')
                   for t in TASKS]
        with patch('quality.decomp45.review.read_private',return_value=answers):
            jobs = requests(None,TASKS,True)
            self.assertEqual(len(jobs),12)
            for job in jobs:
                f,h = sorted(job['requests'])
                self.assertIn(f[1], h[1])
                self.assertIn('candidate', h[1])
            answers.pop()
            with self.assertRaises(ValueError):
                requests(None,TASKS,True)

    def test_accounting(self):
        prior = dict(rows=[dict(id='one',arm='C',calls=[1,2])])
        later = dict(guard={},rows=[dict(id='one',arm='H',calls=[3])])
        result = cumulative(prior,later)
        self.assertEqual(result['rows'][0]['calls'],[1,2,3])
        self.assertEqual(later['rows'][0]['calls'],[3])
        with self.assertRaises(ValueError):
            cumulative(prior,result)
