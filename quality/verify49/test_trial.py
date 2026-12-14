"""Offline checks of the routing, exact prompts and published scorecards."""
from pathlib import Path
import sys
import unittest

from quality.verify49 import live_bank, prompts, snippets, summary, trial

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'chat'))
import design_route


class Integrity(unittest.TestCase):
    def test_reproduce(self):
        self.assertEqual(summary.summary(), summary.load('summary'))
        choices = summary.load('choose')
        self.assertEqual(len(choices['rows']), 32)
        for row in choices['rows']:
            item = next(c for c in trial.CASES if c['id'] == row['id'])
            text = design_route.selector(item['question'], int(row['arm']))
            self.assertEqual(text, prompts.selector(item['question'], int(row['arm'])))
            self.assertEqual(row['prompt_sha256'], trial.digest(text))
        for split in ('dev', 'fresh'):
            rows = summary.load(split)
            cases = [c for c in trial.CASES if c['split'] == split]
            expected = {(j['id'], a, trial.digest(t), n) for j in trial.solvers(choices, cases)
                        for a, t, n in j['requests']}
            observed = {(r['id'], r['arm'], r['prompt_sha256'], r['limit'])
                        for r in rows['first']['rows']}
            self.assertEqual(expected, observed)
            self.assertEqual(len(observed), len(rows['first']['rows']))
            for policy, count in rows['summary'].items():
                self.assertEqual(count, sum(not r['attempts'][policy]['failures'] for r in rows['results']))

    def test_live_cases(self):
        self.assertEqual({(c['skill'], c['path']) for c in live_bank.CASES},
                         {(s, p) for s in prompts.CHECKS for p in ('browser', 'editor')})
        for item in live_bank.CASES:
            target = live_bank._EXPECTED[item['id']]
            self.assertEqual(live_bank.grade(item, target), [])
            self.assertTrue(live_bank.grade(item, target + '!'))
            self.assertTrue(design_route.profile(item['question'], item['skill'])['exact'])

    def test_no_answer_keys_in_jobs(self):
        self.assertEqual(len(snippets.CASES), 8)
        for sample in snippets.CASES:
            self.assertEqual(set(sample), {'question', 'id'})
            target = snippets._EXPECTED[sample['id']]
            self.assertEqual(snippets.grade(sample, target), [])
            self.assertTrue(snippets.grade(sample, target + '!'))
        for job in trial.decisions():
            self.assertEqual(set(job), {'id', 'requests'})
            self.assertEqual(len(job['requests']), 2)
            self.assertTrue(all(limit == 12 for _, _, limit in job['requests']))

    def test_automatic_reminder_matches_measured_prompt(self):
        from quality.verify49 import format_bank
        from chat import specialists
        for case in snippets.CASES + format_bank.CASES:
            with self.subTest(case=case['id']):
                text = case['question']
                self.assertIsNone(specialists.select(text))
                result = specialists.select(text, format_hint=True)
                self.assertEqual(result['key'], 'format')
                self.assertEqual(result['guidance'], prompts.FORMAT)
                self.assertIsNone(specialists.select('/plain ' + text, format_hint=True))
