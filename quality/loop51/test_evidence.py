"""Check public measurements against the policy gates without raw responses."""
from pathlib import Path
import unittest

from chat import specialists
from quality.loop51 import campaign, evidence, policies


ROOT = Path(__file__).resolve().parents[2]/'results/2026-12-14/lab-51'


class Decisions(unittest.TestCase):
    def test_strict_and_functional(self):
        for name, suite in evidence.load(ROOT/'summary.json').items():
            base = suite['dev']['direct']
            selected = suite['decision']['selected']
            self.assertEqual(name == 'mbpp', suite['decision']['eligible'])
            for split in ['dev','confirm']:
                if split not in suite:
                    continue
                control = suite[split]['direct']
                for row in suite[split].values():
                    self.assertEqual(sum(row['outcomes'].values()), row['total'])
                    self.assertEqual(row['including_wrappers'], campaign.functional(row))
                    self.assertEqual(row['solved'], control['solved'] + len(row['gained']) - len(row['lost']))
                    self.assertEqual(set(row['grades']), set(control['grades']))
                if split == 'confirm':
                    self.assertFalse(set(base['grades']) & set(control['grades']))
                    winner = suite[split][selected]
                    self.assertEqual(suite['decision']['eligible'],
                                     winner['solved'] >= control['solved'] and
                                     campaign.functional(winner) >= campaign.functional(control))
        self.assertEqual(specialists.AUTOMATIC_SHORT, {'function':policies.STEPS['function'][0]})

    def test_transfer(self):
        study = evidence.load(ROOT/'transfer.json')['results']['humaneval']
        for part in evidence.load(ROOT/'summary.json')['humaneval'].values():
            if 'direct' in part:
                self.assertFalse(set(part['direct']['grades']) & set(study['direct']['grades']))
        for arm, result in study.items():
            self.assertEqual(result['gain'], result['solved']-study['direct']['solved'])
        self.assertLess(study['specialist']['gain'], 0)
        self.assertNotIn('signature', specialists.AUTOMATIC_FULL)

    def test_guidance_gate(self):
        study = evidence.load(ROOT/'calculations.json')
        for domain in ['optimization', 'exact-text']:
            def gain(name):
                def score(arm):
                    return sum(r['passed'] for r in study[name][arm]['cases'].values()
                               if r['selected'] == domain)
                return score('profile') - score('direct')
            self.assertTrue(gain('fresh') >= 0 and gain('fresh')+gain('check') > 0)
            self.assertIn(domain, specialists.AUTOMATIC_FULL)
        for arm, result in study['final'].items():
            self.assertEqual(len(result['cases']), 5)
            self.assertEqual(sum(r['passed'] for r in result['cases'].values()), result['solved'])
