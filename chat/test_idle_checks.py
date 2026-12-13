"""Only inert strings reach the checker."""
import unittest

from idle_checks import inspect_answer


class IdleChecks(unittest.TestCase):
    def test_grounded_integer(self):
        question = 'Implement fee(n) in Python.\nassert fee(3) == 7'
        reply = 'def fee(n):\n    return n * 2'
        for answer in (reply, '```python\n'+reply+'\n```'):
            result = inspect_answer(question, answer)
            self.assertEqual(set(result), {'title','evidence','suggestion'})
            self.assertEqual(result['title'], 'Example does not match')
            self.assertIn('fee(3)', result['evidence'])
            self.assertIn('7', result['evidence'])
            self.assertIn('6', result['evidence'])
        self.assertIsNone(inspect_answer(question, reply+' + 1'))

    def test_supplied_tests_only(self):
        assertion = 'assert fee(1, discount=2) == 3'
        reply = 'def fee(n): return n'
        self.assertIsNone(inspect_answer('Change fee in Python.',reply,assertion))
        finding = inspect_answer('Keep the existing tests passing.',reply,assertion)
        self.assertEqual(finding['title'], 'Caller mismatch')
        self.assertIsNone(inspect_answer(assertion,'def fee(n, **kwargs): return n'))

    def test_one_finding_priority(self):
        question = 'assert cost(0) == 0\nassert cost(3, 4) == 12'
        result = inspect_answer(question,'def cost(n): return n+1')
        self.assertEqual(result['title'],'Caller mismatch')
        self.assertIn('cost(3, 4)',result['evidence'])

    def test_defaults_and_boundaries(self):
        reply = 'def due(n, bias=1, *, pad=3): return n + bias + pad'
        self.assertIsNone(inspect_answer('assert due(-1) == 3',reply))
        self.assertIsNone(inspect_answer('assert due(1, pad=1) == 3',reply))
        self.assertEqual(inspect_answer('assert due(1, 2, 3) == 6',reply)['title'],'Caller mismatch')
        self.assertEqual(inspect_answer('assert due(8) == 0','def due(n): return 1 if n >= 8 else 0')['title'],
                         'Example does not match')

    def test_refuse_unsupported(self):
        for reply in ('def x(', 'not a function', 'def f(n): return n ** 1000000',
                      'def f(n): return n // 0', 'def f(n): return n * (2 ** 120)',
                      'def f(n): return sum([n, 1])', 'def f(n): return print(n)',
                      'def f(n): return "text"', 'def f(n): return n ** n',
                      'def f(n): return unbound', 'def f(n): return n\nprint(1)',
                      'def f(n): return '+'-'*1000+'n', '@wrap\ndef f(): return 0',
                      'def f(n): return '+'1'*5000):
            self.assertIsNone(inspect_answer('assert f(2) == 14',reply))
        self.assertIsNone(inspect_answer('assert f(*items) == 1','def f(n): return 3'))
        self.assertIsNone(inspect_answer('assert f(2) == 1','def f(n): return 3','a'*110001))
        self.assertIsNone(inspect_answer('assert x.f(2) == 1','def f(n): return 3'))
        self.assertIsNone(inspect_answer('assert f(2) == 1',None))

    def test_json(self):
        question = 'Return only a JSON object with exactly these keys: source.py, tests.py.'
        self.assertIsNone(inspect_answer(question,'{"tests.py": 3, "source.py": 4}'))
        self.assertEqual(inspect_answer(question,'{}')['title'],'JSON keys differ')
        self.assertEqual(inspect_answer(question,'{"source.py":1,"tests.py":2,"extra":3}')['title'],
                         'JSON keys differ')
        for answer in ['[]', 'Here it is: {}', 'null', '{invalid}']:
            finding = inspect_answer(question,answer)
            self.assertEqual(finding['title'], 'JSON format mismatch')
            self.assertNotIn('invalid',finding['evidence'])
        self.assertIsNone(inspect_answer('Never return only a JSON object.', 'Here it is: {}'))
        self.assertIsNone(inspect_answer('Explain this JSON object.', 'This is text.'))
        self.assertIsNone(inspect_answer(question, '['*3000+']'*3000))

    def test_budget(self):
        question = '\n'.join(['assert scale(1) == 2']*20+['assert scale(2) == 7'])
        self.assertIsNone(inspect_answer(question,'def scale(n): return n*2'))
