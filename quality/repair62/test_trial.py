"""Local controls with synthetic data."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest

from quality.repair62 import prepare, report
from quality.repair62.evaluate import check


class Trial(unittest.TestCase):
    def test_isolated_bundle(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/'bundle'
            prepare.prepare(p, 'speed')
            for line in (p/'inputs.sha256').read_text().splitlines():
                digest, name = line.split('  ')
                self.assertEqual(hashlib.sha256((p/name).read_bytes()).hexdigest(), digest)
            commands = """import worker, json
for a in 'ABC':
    args, env = worker.launch(a)
    print(json.dumps([args[-1], 'group15' in env['LD_LIBRARY_PATH']]))
"""
            rows = subprocess.check_output([sys.executable, '-B', '-c', commands], cwd=p)
            self.assertEqual(list(map(json.loads, rows.splitlines())),
                             [['4', False], ['4', True], ['3', True]])
            with self.assertRaises(FileExistsError):
                prepare.prepare(p, 'speed')

    def test_parity_and_order(self):
        rows = [dict(arm=arm, id=t['id'], input=200, finish='length', sha256='0'*64,
                     generated=192, generation_ms=5000 if arm == 'A' else 4000,
                     seconds=6 if arm == 'A' else 5, proposed=250, accepted=140)
                for q, arm, tasks in prepare.schedule('speed') for t in tasks]
        self.assertEqual(''.join(r['arm'] for r in rows), 'ABCCBAABC')
        result = report.speed(rows)['comparisons']
        self.assertTrue(result['AB']['passed'])
        self.assertFalse(result['BC']['passed'])
        rows[0]['sha256'] = 'a'*64
        self.assertFalse(report.speed(rows)['comparisons']['AB']['passed'])
        with self.assertRaises(ValueError):
            report.speed(rows[1:])

    def test_examples_can_mislead(self):
        case = SimpleNamespace(name='step', args=['x'], checks=[([2], 3)], example=([0], 1),
                               caller_checks=[([7], 8)],
                               wrap=lambda src: 'def run(x):\n    '+src+'\n    return step(x)')
        row = dict(finish='stop', answer='def step(x): return 1')
        result = check(case, row)
        self.assertTrue(result['example'])
        self.assertEqual(result['caller'], {'wrong': 1})
        self.assertFalse(result['solved'])
        row['answer'] = 'def step(x): return x + 1'
        self.assertTrue(check(case, row)['solved'])
        row['finish'] = 'length'
        self.assertFalse(check(case, row)['solved'])

    def test_delivery(self):
        row = dict(id='caption', finish='stop', choice=None, normalized='C')
        self.assertEqual(report.delivery([row])['caption'], dict(choice='format', normalized='pass'))
        with self.assertRaises(ValueError):
            report.delivery([dict(row, choice='A')])

    def test_only_prompts_and_expected_runtime_go_to_board(self):
        from quality.repair62.cases import jobs
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/'trial'
            prepare.prepare(p, 'code')
            plan = json.loads((p/'schedule.json').read_text())['plan']
            self.assertEqual(plan, [[q, 'B', jobs()] for q in ('IQ1_M', 'IQ2_XXS')])
            for local in ('cases.py', 'test_cases.py', 'evaluate.py', 'grade.py'):
                self.assertFalse((p/local).exists())
            for q, arm, tasks in plan:
                for task in tasks:
                    self.assertEqual(set(task), {'id', 'prompt'})

    def test_incomplete_or_misaligned_grade_is_rejected(self):
        from quality.repair62.evaluate import evaluate
        rows = [dict(quant=q, id=t['id'], input=240, finish='length', answer='private',
                     generated=3072, generation_ms=85000, seconds=87, proposed=3000, accepted=1500)
                for q, arm, tasks in prepare.schedule('code') for t in tasks]
        result = evaluate(rows)
        self.assertNotIn('private', json.dumps(result))
        self.assertEqual(result['models']['IQ1_M']['delivery'], {'cutoff': 12})
        with self.assertRaisesRegex(ValueError, 'Incomplete'):
            evaluate(rows[:-1])
        rows[0]['input'] += 1
        with self.assertRaisesRegex(ValueError, 'Unequal'):
            evaluate(rows)
