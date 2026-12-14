"""Offline checks with synthetic metadata. No inference, program execution or secrets."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from quality.loop51 import batch, campaign, compare, policies, virtual


class Controls(unittest.TestCase):
    def test_stop_rules(self):
        for scores, winner in [([2, 2, 1, 1, 2, 1], 'direct'), ([3], 'direct'), ([0, 1, 2, 1, 2, 1], '0'),
                               ([0, 1, 1, 2, 2, 3], '3'), ([0, 0, 0, 1, 1, 2, 2], '3')]:
            def trial(policy, base):
                self.assertEqual(policy == 'direct', base is None)
                return dict(solved=scores[campaign.MENU.index(policy)], total=3)
            trials, choice = campaign.develop(trial)
            self.assertEqual(len(trials), len(scores))
            self.assertEqual(choice, winner)

    def test_no_functional_regression(self):
        trials = {'direct':dict(solved=3, outcomes={'wrapper':3}),
                  'profile':dict(solved=5, outcomes={'wrapper':0})}
        self.assertEqual(campaign.choose(trials), 'direct')
        trials['profile']['outcomes']['wrapper'] = 1
        self.assertEqual(campaign.choose(trials), 'profile')

    def test_preserve_requests(self):
        for question in ['Implement a Python function that sorts a tuple.',
                         'What is the probability of rolling 2 or 3 on a fair die?']:
            self.assertEqual(policies.render(question, 'direct')[0], question)
            for policy in campaign.MENU[1:]:
                self.assertTrue(policies.render(question, policy)[0].startswith(question+'\n\n'))
        self.assertEqual(policies.render('/plain Write a function', 'profile')[0], '/plain Write a function')

    def test_batch_invariants(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)/'unit'
            tasks = [dict(id='sample', prompt='Write 15 as a binary integer.')]
            jobs = batch.prepare(root, tasks)
            self.assertEqual(batch.prepare(root, tasks), jobs)
            with self.assertRaises(ValueError):
                batch.prepare(root, tasks, 1536)
            with self.assertRaises(ValueError):
                batch.prepare(root, tasks+tasks)
            (root/'remote').write_text('../invalid')
            with self.assertRaises(ValueError):
                batch.remote_path(root)
            with self.assertRaises(ValueError):
                campaign.private(Path.cwd())

    def test_prompt_boundary(self):
        for i, question, _ in compare.examples():
            text, route = compare.request(question, 'tool')
            self.assertTrue(text.startswith(question))
            self.assertIn('JSON', text)
            self.assertEqual(route, ['exact-text', 'optimization', 'math'][int(i)//2])

    def test_compare_values(self):
        self.assertFalse(virtual.same(1, True, 0))
        self.assertTrue(virtual.same([1.00001], [1], .001))
        self.assertFalse(virtual.same(['tuple', [1]], ['list', [1]], 0))

    def test_cutoffs_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            tasks = [dict(id='x', prompt='Count the vowels in the string banana.')]
            rows = [dict(id='x', finish='length', predicted_n=3072, wall_s=60)]
            with patch.object(batch, 'run', return_value=({}, rows, ['3'])):
                report = campaign.trial(Path(tmp), tasks, 'direct', lambda *args: {'x':'pass'})
                self.assertEqual(report['grades'], {'x':'cutoff'})
