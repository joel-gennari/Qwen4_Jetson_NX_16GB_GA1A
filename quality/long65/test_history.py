import unittest
from quality.long65.history import histories


class TestHistory(unittest.TestCase):
    def test_fixed(self):
        for short, long in zip(histories('medium'), histories('long'), strict=True):
            self.assertEqual(short['turns'][::4], long['turns'][::4])
            self.assertEqual(short['fixed'],long['fixed'])
            self.assertEqual(short['expected'],long['expected'])
            self.assertEqual(len(long['turns']),9)
            for i in (1,2,3,5,6,7):
                self.assertEqual(short['turns'][i].splitlines()[1:],long['turns'][i].splitlines()[1::5])

    def test_keys(self):
        data, repair = histories('long')
        last = {}
        for row in data['fixed'].splitlines()[1:]:
            route, state, code = row.split()
            if state == 'cleared':
                last[route] = code
        self.assertEqual('|'.join(last[key] for key in 'GL'),data['expected'])
        fields = ['reference','fee','net','tax']
        expr = ', '.join(f'row[{fields.index(field)}]' for field in ('tax','net','fee'))
        self.assertEqual('return (' + expr + ')',repair['expected'])
