"""Independent local reference calculations for the longer conversations."""
import unittest

from quality.distill64.stress import CASES


class StressTests(unittest.TestCase):
    def test_inputs(self):
        self.assertEqual(len(CASES), 6)
        self.assertEqual(len({c['id'] for c in CASES}), 6)
        self.assertEqual(len({c['category'] for c in CASES}), 6)
        self.assertEqual(sum(bool(c['fixed']) for c in CASES), 4)
        for c in CASES:
            with self.subTest(case=c['id']):
                self.assertEqual(c['split'], 'stress')
                self.assertTrue(3 <= len(c['turns']) <= 5)
                text = ' '.join(c['turns'])
                self.assertTrue(190 <= len(text.split()) <= 300)
                self.assertTrue(0 < len(c['ideal'].split()) < len(text.split()))
                self.assertTrue(c['expected'].strip())
                self.assertEqual(c['expected'], c['expected'].strip())
                for anchor in c['anchors']:
                    self.assertIn(anchor, text)
                    self.assertIn(anchor, c['ideal'])

    def test_references(self):
        fixed = {c['id']: c['fixed'] for c in CASES}

        def rows(name):
            return [line.split() for line in fixed[name].splitlines()[1:]]

        directions = ('NORTH', 'EAST', 'SOUTH', 'WEST')
        # Ignore the first three bells. Left at the whistle, omit the echo.
        end = directions.index('WEST') + 2 - 1 + (4 - 1)
        juice = 4 * 2000 + 1400 - 350
        coats = {}
        for cast, tag, action in rows('costume'):
            if cast == 'junior':
                if action == 'IN':
                    del coats[tag]
                else:
                    coats[tag] = action
        notice = fixed['press'].replace('6 pm', '8 pm').replace('Birch', 'Ash')
        before, middle, after = notice.split('East')
        latest = {key: n for n, (mode, key) in enumerate(rows('packets')) if mode != 'test'}
        venues = []
        for name, seats, hire, cleaning, distance in rows('orchard'):
            total = int(hire) + int(cleaning)
            if int(seats) >= 45 and total <= 650:
                venues.append((int(distance), total, name))
        self.assertEqual({c['id']: c['expected'] for c in CASES}, {
            'compass': directions[end % 4],
            'harvest': str(juice // 250),
            'costume': '/'.join(coats),
            'press': before + 'East' + middle + 'West' + after,
            'packets': ''.join(sorted(latest, key=latest.get)[:3]),
            'orchard': min(venues)[2],
        })


if __name__ == '__main__':
    unittest.main()
