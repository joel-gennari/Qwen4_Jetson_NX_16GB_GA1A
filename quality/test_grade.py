import unittest
from grade import grade
class Grader(unittest.TestCase):
    def test_standard_library_diagnostic(self):
        code='def f(xs): from collections import deque; return deque(xs).pop()'
        cases=[(([1,2],),2)]
        self.assertEqual(grade('f',code,cases),['unsupported'])
        self.assertEqual(grade('f',code,cases,collections_check=True),['pass'])
        self.assertEqual(grade('f',code.replace('collections','other'),cases,collections_check=True),['unsupported'])

    def test_lowercase_diagnostic_is_isolated(self):
        cases = [(['b'], True), (['A'], False)]
        code = 'def f(s): return s.islower()'
        self.assertEqual(grade('f',code,cases), ['unsupported']*2)
        self.assertEqual(grade('f',code,cases,islower_check=True), ['pass']*2)
        self.assertEqual(grade('f',code.replace('islower', 'isupper'),cases,
                               islower_check=True), ['unsupported']*2)
        self.assertEqual(grade('f',code,cases), ['unsupported']*2)

    def test_outcomes(self):
        tests=[(([1,2],),3)]
        for body,expected in [
            ('return sum(xs)','pass'),('return xs','wrong'),('xs.pop(); return 3','mutated'),
            ('return open("file")','unsupported'),('import os','unsupported'),
            ('return (1).__class__','unsupported'),('return xs[3]','IndexError'),('if','parse')]:
            with self.subTest(body=body):
                self.assertEqual(grade('f','def f(xs): '+body,tests),[expected])

if __name__=='__main__': unittest.main()
