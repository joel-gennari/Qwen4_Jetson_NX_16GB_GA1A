import unittest

from quality.response_format import choice, function
from quality.grade import grade


class Delivery(unittest.TestCase):
    def test_whole_choice(self):
        for s in ('A', ' **A** ', '__A__', '`A`', '[A]', '(A)', 'A.', r'\boxed{A}', '```\nA\n```'):
            self.assertEqual(choice(s), 'A')
        for s in ('A or B', '**A** and B', '**A', 'AA', 'Answer A', 'A?', 'not A', '', None):
            self.assertIsNone(choice(s))

    def test_delivery(self):
        code = 'def twice(x):\n    return x*2'
        block = '```Python\n'+code+'\n```'
        for raw, label in [(code, 'plain'), (block, 'fenced')]:
            result, src = function(raw, 'twice', ['x'])
            self.assertEqual((result, src), (label, code))
            self.assertEqual(grade('twice', src, [([2], 4), ([-2], -4)]), ['pass']*2)
        for s in (block+block, block+'\nMaybe', 'Try this:\n'+block, block[:-1],
                  code+'\n'+code, code.replace('(x)', '(b)'), '@wrapper\n'+code,
                  'import sys\n'+code, 'def twice(x=1): pass', None):
            self.assertIsNone(function(s, 'twice', ['x'])[1])
