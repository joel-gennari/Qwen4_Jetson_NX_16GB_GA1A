"""Offline checks for experimental routing, paired budgets and positional controls."""
from collections import Counter
import json
from pathlib import Path
import tempfile
import unittest

from quality.design48 import domain, markers, more, outcomes, solve
from quality.design48.bench import digest
from quality.quiz48.runs import question


OUT = Path(__file__).resolve().parents[2] / 'results/2026-12-14/lab-48'


class Followup(unittest.TestCase):
    def test_paired_challenges(self):
        jobs, refs = more.bundle([4812, 4813, 4814])
        self.assertEqual([len(j['requests']) for j in jobs], [1, 1, 2])
        first, second = jobs[-1]['requests']
        self.assertEqual(first[1], second[1])
        self.assertEqual(first[1], question()['prompt'])
        self.assertEqual(refs[4814], question()['scan'])
        self.assertNotIn(refs[4814], first[1])
        with self.assertRaises(ValueError):
            more.bundle([4801])

    def test_ruler_round_trip(self):
        for job in markers.jobs():
            raw = question(job['id'])['prompt'].split()[-1]
            text = next(t for arm, t, _ in job['requests'] if arm == 'marked')
            lines = [line.split() for line in text.splitlines()[1:]]
            self.assertEqual([int(p) for p, _ in lines], list(range(1, len(raw)+1, 10)))
            self.assertEqual(''.join(data for _, data in lines), raw)
        self.assertEqual(markers.score('4, 7', '4,7', True),
                         dict(exact=False, valid=True, matching=2))
        for answer, stopped in [('4,7,3', True), ('4,7', False), ('4,?', True)]:
            self.assertEqual(markers.score(answer, '4,7', stopped)['matching'], 0)

    def test_domain_probe(self):
        data = json.loads((OUT / 'domain.json').read_text())
        for job, row in zip(domain.jobs(), data['rows']):
            self.assertEqual(digest(job['requests'][0][1]), row['prompt_sha256'])
        rows = [r for r in data['rows'] if r['split'] == 'fresh']
        self.assertEqual(len(rows), 30)
        for method in ('local', 'model'):
            right = sum(r[method] == r['expect'].replace('X', 'G') for r in rows)
            self.assertEqual(right, data['summary']['fresh'][method]['correct'])

    def test_menu_and_budgets(self):
        self.assertEqual(Counter(label for _, label, _, _ in outcomes.BANK),
                         dict(C=3, W=3, G=3, F=3))
        probe = dict(rows=[])
        for job, (key, target, question_text, _) in zip(outcomes.decisions(), outcomes.BANK):
            self.assertEqual(job['id'], key)
            menus = {}
            for arm, prompt, budget in job['requests']:
                self.assertEqual(budget, 0)
                self.assertTrue(prompt.endswith('Request: ' + question_text))
                menus[arm] = prompt.splitlines()
                probe['rows'].append(dict(id=key, arm=arm, pick=target if arm == 'strict' else '?'))
            self.assertEqual(menus['strict'][2:6], menus['flip'][2:6][::-1])
            self.assertEqual(menus['strict'][6:], menus['flip'][6:])
        for _, _, _, _, _, branches in solve.assignments(probe):
            self.assertEqual(branches['flip'], 'picked-G')
            self.assertEqual(branches['direct'], 'fixed-G')
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / 'solver'
            solve.prepare(root, probe)
            self.assertEqual(json.loads((root/'jobs.json').read_text()), solve.jobs(probe))
            self.assertIn("3060 if arm.startswith('picked-') else 3072", (root/'client.py').read_text())

    def test_literal_policy(self):
        from chat.specialists import select
        from quality.design48.literal import CASES
        from quality.design48.candidate import revised
        for key, text, _ in CASES:
            with self.subTest(key=key):
                self.assertIsNone(select(text))
                self.assertEqual(select('/frontend ' + text)['guidance'], revised('frontend'))
