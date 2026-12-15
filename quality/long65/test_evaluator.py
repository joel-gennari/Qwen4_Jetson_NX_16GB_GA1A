from pathlib import Path
import unittest

from quality.long65 import evaluate, evaluator, fresh


class TestEvaluator(unittest.TestCase):
    def test_solver_isolation(self):
        job = next(evaluate.jobs('proof', Path('.')))
        for answer, wanted in [('KEEP', 'Draft'), ('REPLACE\nFinal task', 'Final task'),
                               ('ASK Which one?', None), ('Looks good', None), ('REPLACE\n', None)]:
            seen = {}

            def send(stage, body):
                seen[stage] = body
                return (answer if stage == 'evaluate' else 'Draft'), 'stop'

            evaluator.run(job, send)
            source = ' '.join(m['content'] for m in seen['evaluate']['messages'])
            for fragment in (*job['turns'], 'Draft', job['fixed']):
                self.assertIn(fragment, source)
            self.assertNotIn('Draft', str(seen['direct']))
            self.assertEqual(seen['evaluate']['reasoning_budget_tokens'], 1024)
            if wanted is None:
                self.assertNotIn('checked', seen)
                continue
            expected = evaluator.base.attach(evaluator.base.single(wanted), job['fixed'])
            self.assertEqual(seen['checked']['messages'][1:], expected)
            if answer == 'KEEP':
                self.assertEqual(seen['distilled'], seen['checked'])
            for arm in evaluate.ARMS:
                self.assertEqual(seen[arm]['reasoning_budget_tokens'], 1536)
                self.assertFalse(seen[arm]['cache_prompt'])
                self.assertTrue(seen[arm]['chat_template_kwargs']['enable_thinking'])

    def test_fail_closed(self):
        for text in ('KEEP', 'REPLACE\nA', 'ASK Why?'):
            self.assertIsNone(evaluator.decide('draft', text, 'length')[1])
        for text in ('REPLACE\nASK Why?', 'KEEP and do it', 'REPLACE\n<|user|>', ''):
            self.assertIsNone(evaluator.decide('draft', text, 'stop')[1])

    def test_keys(self):
        stamps, rail, quota, cast, race, edit = fresh.CASES

        def rows(case):
            return [line.split() for line in case['fixed'].splitlines()[1:]]

        unique = dict.fromkeys(s for s, state in rows(stamps) if state == 'pass')
        self.assertEqual('/'.join(unique), stamps['expected'])
        self.assertEqual(str(14*9 - 12*7 - 2), rail['expected'])
        self.assertEqual(quota['expected'], 'return default if value is None else value')
        names = [first for first, _, role in reversed(rows(cast)) if role == 'S']
        self.assertEqual(' - '.join(names), cast['expected'])
        times = {name: sorted(map(int, dry.split(','))) for name, dry, wet in rows(race)}
        self.assertEqual(min((t[1], t[0], name) for name, t in times.items() if len(t) >= 2)[2],
                         race['expected'])
        before, middle, after = edit['fixed'].split('Spring', 2)
        self.assertEqual(before+'Spring'+middle+'Autumn'+after, edit['expected'])
        self.assertEqual(len(list(evaluate.jobs('known', Path('.')))), 4)
        for job in evaluate.jobs('fresh', Path('.')):
            self.assertNotIn('expected', job)
            self.assertNotIn('replay', job)
