import csv
from pathlib import Path
import unittest
from unittest.mock import patch

from ista import check


class Project(unittest.TestCase):
    def test_controls(self):
        self.assertEqual(check.controls(), {
            'deployed_tps': 52.6302, 'matched_tps': 51.5298, 'ista_tps': 32.5369,
            'target_tps': 47.37, 'target_ms_per_pass': 79.479, 'required_saving_ms': 36.233,
        })

    def test_layout(self):
        with Path(__file__).with_name('layers.csv').open() as f:
            rows = list(csv.DictReader(f))
        self.assertEqual([int(r['layer']) for r in rows], list(range(41)))
        self.assertEqual([r['role'] for r in rows], ['decoder']*40 + ['excluded'])
        active = rows[:40]
        self.assertTrue(all(r['gate'] == r['up'] for r in active))
        self.assertEqual(sum(r['gate'] == 'IQ2_XXS' for r in active), 15)
        self.assertEqual(sum(r['down'] == 'IQ3_S' for r in active), 16)
        self.assertEqual(sum(r['down'] == 'IQ3_XXS' for r in active), 2)

    def test_different_header(self):
        with patch.object(check, 'inspect_layout', return_value=({}, {})):
            with self.assertRaisesRegex(ValueError, 'Unexpected ISTA'):
                check.layout_for('unused')

    def test_retained_trials(self):
        from ista.progress import progress, verify
        result = progress()
        self.assertEqual([r['candidate_tps'] for r in result['steps']],
                         [36.8529, 38.5414, 39.7014, 40.1974, 43.0254, 44.1457, 44.7439,
                          45.1405, 45.322, 45.9361])
        self.assertEqual(result['owner_goal']['required_saving_ms'], 6.662)
        self.assertEqual(result['draft_goals']['thinking']['passes'], 1086)
        self.assertFalse(result['speed_target_reached'])
        with self.assertRaisesRegex(ValueError,'different control'):
            verify(check.LAB.parent/'lab-101/ista101/pairs',None,'0'*64)

    def test_draft_goal(self):
        from ista.progress import draft_goal
        arm = dict(proposed=40, accepted=24, tokens=40, generation_s=1,
                   ms_per_pass=100, generation_tps=40)
        self.assertEqual(draft_goal(arm)['max_passes'],8)
        self.assertEqual(draft_goal(arm)['required_acceptance_pct'],81.25)
        with self.assertRaises(ValueError):
            draft_goal(dict(arm, proposed=39))

    def test_all_first_passes(self):
        from ista.repairs import comparison
        result = comparison(all_first=True)
        self.assertEqual(result['tasks'], 20)
        self.assertEqual(set(result['results']), {'direct', 'guided512'})
        scores = result['results']['guided512']
        self.assertEqual([scores[m]['solves'] for m in ('ista','gaia')], [19, 11])
        self.assertTrue(all(s['retries'] == 0 for s in scores.values()))
