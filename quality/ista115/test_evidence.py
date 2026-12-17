from pathlib import Path
import unittest

from quality.ista110.bundle import verified
from quality.ista110.plan import jobs
from quality.ista113.test_branches import disjoint, references
from quality.ista114.test_repairs import SOLUTIONS
from quality.ista115.evidence import CASES, ORIGINAL, EXAMPLES, PROBES


class Evidence(unittest.TestCase):
    def test_only_two_added_examples(self):
        cases, arms = verified('evidence')
        disjoint(self, cases, PROBES)
        for old, case in zip(ORIGINAL, cases, strict=True):
            self.assertEqual(vars(old), vars(case))
            self.assertTrue(all(x[0] != y[0] for x in EXAMPLES[case.id] for y in PROBES[case.id]))
            for a, b in zip(jobs(old, arms), jobs(case, arms), strict=True):
                prefix, tail = a['prompt'].split('Return only one Python')
                self.assertTrue(b['prompt'].startswith(prefix))
                self.assertTrue(b['prompt'].endswith('Return only one Python' + tail))
                self.assertEqual(b['prompt'].count('Checked example:'), 3)

    @unittest.skipUnless(Path('/usr/bin/sandbox-exec').is_file(), 'Restricted Mac grader')
    def test_new_checks(self):
        references(self, CASES, PROBES, SOLUTIONS)

    def test_replay(self):
        import json
        from quality.ista113.replay import ROOT
        from quality.ista115.recheck import compare
        path = ROOT/'lab-115'
        scores = compare(json.loads((path/'screens.json').read_text()))
        self.assertEqual(scores, json.loads((path/'summary.json').read_text()))
        for task in scores.values():
            for model in task.values():
                self.assertEqual(model['two']['calls']['A'], 6)
                self.assertNotIn('B', model['two']['calls'])
