"""Handwritten synthetic scheduling checks. No model, external files or device."""
from itertools import product
import json
import unittest

from quality.calculation51 import calculator, solve


CALL = '{"op":"schedule","jobs":"J1","policy":"shortest","tie_break":"name"}'


def question(rows):
    return ('One machine runs one job at a time, without preemption. When free, take the '
            'shortest available job, breaking ties by alphabetically earliest name. '
            f'Jobs are (name, arrival minute, duration): {rows}. '
            'Give completion minutes in alphabetical job order. Return only a JSON array of integers.')


class Schedule(unittest.TestCase):
    def test_reference_and_dispatch(self):
        # B is waiting before A. A arrives exactly as Z finishes and wins the tie.
        text = question('(B,2,3), (Z,0,5),\n(A, 5, 3), (AA, 30, 1)')
        self.assertEqual(calculator.sources(text),
                         {'J1': [('B', 2, 3), ('Z', 0, 5), ('A', 5, 3), ('AA', 30, 1)]})
        sent = []
        self.assertEqual(solve.solve(text, lambda prompt: sent.append(prompt) or CALL),
                         ('optimization', json.loads(CALL), '[8,31,11,5]'))
        self.assertEqual(sent, [])
        with self.assertRaisesRegex(ValueError, 'tie rule'):
            solve.solve(text.replace('shortest', 'longest'), self.fail, explicit=True)
        self.assertEqual(calculator.run(text, CALL, accept_lists=False), '[8,31,11,5]')
        explicit = text.replace('alphabetical job', 'A,AA,B,Z').replace(
            'Return only a JSON array of integers.', 'Return just a JSON array, no Markdown or explanation.')
        self.assertEqual(calculator.run(explicit, CALL), '[8,31,11,5]')
        multiline = text.replace('Jobs are (name, arrival minute, duration):',
                                 'Jobs\nare\t(name,  arrival\nminute,\tduration):')
        self.assertEqual(calculator.sources(multiline), calculator.sources(text))
        self.assertIn(CALL, calculator.prompt(multiline))
        self.assertEqual(calculator.run(multiline, CALL), '[8,31,11,5]')
        self.assertEqual(solve.domain('/algorithm '+explicit), 'optimization')
        self.assertIsNone(solve.domain('/plain '+explicit))

    def test_against_minute_by_minute_simulation(self):
        for jobs in product(product(range(3), (1, 2)), repeat=3):
            pending = dict(zip('CAB', jobs))
            rows = ', '.join(f'({name},{a},{d})' for name, (a, d) in pending.items())
            finished = {}
            for minute in range(9):
                ready = [(d, name) for name, (a, d) in pending.items() if a <= minute]
                if not ready or minute < max(finished.values(), default=0):
                    continue
                duration, name = min(ready)
                finished[name] = minute + duration
                del pending[name]
            self.assertEqual(json.loads(calculator.run(question(rows), CALL)),
                             [finished[name] for name in 'ABC'])

    def test_bounds(self):
        names = [''.join(pair) for pair in product('ABCDEFGH', repeat=2)]
        rows = ','.join(f'({name},99999999,99999999)' for name in reversed(names))
        self.assertEqual(json.loads(calculator.run(question(rows), CALL)),
                         [99999999 * i for i in range(2, 66)])
        self.assertIsNone(calculator.run(question(rows+', (Z,0,1)'), CALL))
        for bad in ('', '(A,1,0)', '(A,-1,2)', '(A,0,-1)', '(A,0,2.5)', '(A,0,1e3)',
                    '(A,100000000,2)', '(A,0,100000000)', '(A,0,1),(A,0,2)',
                    '(a,0,1)', '(A1,0,1)', '(Ä,0,1)', '(ABCDEFGHI,0,1)', '(,0,1)',
                    '(A,0,1),', '(A,0,1) (B,1,2)', '(A,1,2), bad, (B,2,1)'):
            with self.subTest(rows=bad):
                self.assertIsNone(calculator.run(question(bad), CALL))

    def test_no_ambiguous_or_mixed_requests(self):
        text = question('(A,0,3), (B,0,3)')
        for old, new in [('One machine', 'Two machines'), ('without preemption', 'with preemption'),
                         ('shortest', 'longest'), ('alphabetically earliest', 'latest'),
                         (', breaking ties by alphabetically earliest name', ''),
                         ('alphabetical job', 'B,A'), ('alphabetical job', 'A'),
                         ('completion', 'waiting'), ('duration', 'duration, priority'),
                         ('integers.', 'integers. Actually run B first.')]:
            changed = text.replace(old, new)
            with self.subTest(question=changed):
                self.assertNotIn('J1', calculator.sources(changed))
                self.assertNotIn(CALL, calculator.prompt(changed))
                self.assertIsNone(calculator.run(changed, CALL))
        self.assertIsNone(calculator.run(text + ' ' + text, CALL))
        self.assertIsNone(calculator.run('Calculate 5 + 3.', CALL))

    def test_no_copied_rows_or_other_operations(self):
        text = question('(A,0,3)')
        call = json.loads(CALL)
        for wrong in [dict(jobs=[['A', 0, 3]]), dict(jobs='J2'), dict(jobs='V1'),
                      dict(policy='longest'), dict(tie_break='arrival'), dict(order=['A'])]:
            self.assertIsNone(calculator.run(text, json.dumps(dict(call, **wrong))))
        for bad in [CALL.replace(',"tie_break":"name"', ''),
                    CALL.replace('"J1"', '"J2","jobs":"J1"'), '{"op":"calc","expr":"3"}']:
            self.assertIsNone(calculator.run(text, bad))
