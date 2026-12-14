"""Independent checks of the allowed operations. No model or downloaded content."""
from itertools import combinations, permutations
import json
from random import Random
import unittest

from quality.calculation51 import calculator as calc
from quality.calculation51.examples import EXAMPLES


class Calculator(unittest.TestCase):
    def test_equivalent_data(self):
        text = 'Values are 0, 1, 4, 5 in order.'
        call = dict(op='subsets', values=[0,1,4,5], size=2, sum=5, spacing='any')
        raw = json.dumps(call)
        self.assertEqual(calc.run(text, raw), '2')
        self.assertIsNone(calc.run(text, raw, accept_lists=False))
        for wrong in ([0,1,4,3], [False,1,4,5], [0,4,1,5], 'V7'):
            self.assertIsNone(calc.run(text, json.dumps(dict(call, values=wrong))))
        call = dict(op='observe', items=['A','B','C'], hidden=1, orders=['AB'], seen='B', query='A')
        self.assertEqual(calc.run('Observe A B C', json.dumps(call)), '1/1')
        for bad in (['AB','C'], ['A',2,'C'], ['A','B','B']):
            self.assertIsNone(calc.run('Observe A B C', json.dumps(dict(call, items=bad))))

    def test_fixtures(self):
        for question, call, wanted in EXAMPLES:
            with self.subTest(operation=call['op']):
                self.assertTrue(calc.prompt(question).startswith(question))
                self.assertIn('"op":"'+call['op']+'"', calc.prompt(question))
                self.assertEqual(calc.run(question, json.dumps(call)), wanted)

    def test_subsets(self):
        random = Random(7181)
        for n in range(2, 10):
            weights = [random.randint(-2, 4) for _ in range(n)]
            for size in range(n+1):
                for spacing in ('cycle', 'line', 'any'):
                    histogram = {}
                    for picked in combinations(range(n), size):
                        if spacing != 'any' and any(i+1 in picked for i in picked):
                            continue
                        if spacing == 'cycle' and {0, n-1} <= set(picked):
                            continue
                        total = sum(weights[i] for i in picked)
                        histogram[total] = histogram.get(total, 0) + 1
                    for target in set(histogram) | {-99, 0, 1, 99}:
                        self.assertEqual(calc.count_sets(weights, size, target, spacing),
                                         histogram.get(target, 0))

    def test_directed_round_trips(self):
        random = Random(5285)
        for n in range(2, 9):
            matrix = [[random.randrange(-4, 90) for j in range(n)] for i in range(n)]
            def cost(route):
                path = (0,) + route + (0,)
                return sum(matrix[a][b] for a, b in zip(path, path[1:]))
            wanted = min(map(cost, permutations(range(1, n))))
            text = '\n'.join(', '.join(map(str, row)) for row in matrix)
            self.assertEqual(calc.run(text, '{"op":"tour","matrix":"M1"}'), str(wanted))

    def test_observation(self):
        # The order AB can show B only when A is hidden. BA can show B
        # with either A or C hidden. Two copies of BA double its weight.
        self.assertEqual(calc.probability('ABC', 1, ['AB', 'BA', 'BA'], 'B', 'A'), '3/5')
        self.assertEqual(calc.probability('ABC', 1, ['AB'], 'B', 'A'), '1/1')
        self.assertEqual(calc.probability('ABC', 1, ['AB'], 'B', 'C'), '0/1')
        for key, value in [('orders', ['AX']), ('items', 'AAB'), ('query', 'AA'),
                           ('hidden', True), ('orders', 'AB'), ('seen', 'BA')]:
            call = dict(op='observe', items='ABC', hidden=1, orders=['AB'], seen='B', query='A')
            call[key] = value
            self.assertIsNone(calc.run('Example', json.dumps(call)))

    def test_numbers(self):
        for expr, wanted in [('8/2/2', '2'), ('5-4-2', '-1'), ('-(12/8)+-3', '-9/2'),
                             ('1.1 + 0.2', '13/10'), ('2*(3+4)/7', '2'), ('1/(-2/9)', '-9/2')]:
            self.assertEqual(calc.arithmetic(expr), wanted)
        self.assertEqual(calc.arithmetic('-1/40', decimal=True), '-0.025')
        self.assertEqual(calc.arithmetic('22/4', decimal=True), '5.5')
        self.assertIsNone(calc.run('Example', '{"op":"calc","expr":"1/3","decimal":true}'))

    def test_input_references(self):
        text = 'Items "abracadabra" and "COFFEE" cost 1, 2, 3, 4.'
        self.assertEqual(calc.sources(text),
                         {'T1': 'abracadabra', 'T2': 'COFFEE', 'V1': [1, 2, 3, 4]})
        self.assertEqual(calc.run(text, '{"op":"runs","text":"T2","char":"F"}'), '2')
        self.assertEqual(calc.run(text, '{"op":"stride","text":"T1","first":1,"step":1}'),
                         'abracadabra')
        bad = ['0 1 2\n3 4', 'J 0 2\nJ 3 0', 'L 0 1\n1 0', '1 2\n2 1\n1 2']
        for matrix in bad:
            self.assertIsNone(calc.run(matrix, '{"op":"tour","matrix":"M1"}'))

    def test_strict_input(self):
        question = 'Count repeated characters in aaaaabbbaaabbbb.'
        valid = '{"op":"runs","text":"T1","char":"b"}'
        for reply in (None, {}, 'null', '[]', '{"op":"skip"}', '  ', '{', valid+'{}',
                      '{"op":"runs","op":"runs","text":"T1","char":"b"}',
                      '{"op":"stride","text":"T1","first":true,"step":1}',
                      '{"op":"stride","text":"T1","first":1,"step":0}',
                      '{"op":"stride","text":"T1","first":1.0,"step":3}',
                      '{"op":"runs","text":"T1","char":"b","extra":0}',
                      '{"op":"runs","text":"V1","char":"A"}',
                      '{"op":"runs","text":"T3","char":"z"}',
                      '{"op":"calc","expr":NaN}', '{"op":"calc","expr":5}',
                      'Here is my answer '+valid, '```json\n'+valid+'\n```',
                      valid + (' '*2048), '['*1020+']'*1020):
            with self.subTest(reply=str(reply)[:60]):
                self.assertIsNone(calc.run(question, reply))
        self.assertIsNone(calc.run('a'*16385, valid))
        self.assertIsNone(calc.run('a'*4096, '{"op":"stride","text":"T1","first":1,"step":1}'))

    def test_reject_language_and_invalid_arithmetic(self):
        for expr in ('', 'foo', 'abs(1)', '10**10', '9%2', '8//4', '1e5', '1/0',
                     '1/(9-9)', '3 5', '6+', '4)', '((1)', '[42]', '3; 7',
                     '-'*500+'1', '9'*80, '1234567890*'*12+'1'):
            self.assertIsNone(calc.run('Example', json.dumps(dict(op='calc', expr=expr))))
