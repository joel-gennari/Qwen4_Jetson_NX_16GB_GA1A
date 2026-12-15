"""Local checks for the long-form conversational references."""
import unittest

from quality.long65.narrative import CASES


class NarrativeTests(unittest.TestCase):
    def test_request_shape(self):
        self.assertEqual(len(CASES), 2)
        for case in CASES:
            with self.subTest(case=case['id']):
                self.assertEqual(set(case), {'id', 'category', 'turns', 'fixed', 'expected'})
                self.assertIsInstance(case['turns'], tuple)
                self.assertTrue(all(turn.strip() for turn in case['turns']))
                text = ' '.join(case['turns'])
                self.assertTrue(950 <= len(text.split()) <= 1400)
                self.assertNotIn(case['expected'], text)

    def test_scanner(self):
        case, = [c for c in CASES if c['id'] == 'atlas']
        self.assertGreater(len(case['turns']), 1)
        options = []
        for line in case['fixed'].splitlines()[1:]:
            name, width, lid, dpi, seconds, hire = line.split()
            if int(width) >= 326 and lid == 'lift' and int(dpi) >= 600:
                total = int(hire) + 12
                if total <= 95:
                    options.append((int(seconds), total, name))
        options.sort()
        self.assertEqual(len(options), 4)
        self.assertEqual(options[0][0], options[1][0])
        self.assertLess(options[0][1], options[1][1])
        self.assertGreater(options[0][1], 90)
        self.assertEqual(options[0][2], case['expected'])

    def test_programme(self):
        case, = [c for c in CASES if c['id'] == 'airtime']
        self.assertEqual(len(case['turns']), 1)
        self.assertEqual(case['fixed'], '')
        # The opening and credits have no overlap. Only adjacent voices share time.
        length = 11 + 78
        for voice in (62, 91, 55):
            length += voice - 4
        self.assertEqual(str(length + 17), case['expected'])


if __name__ == '__main__':
    unittest.main()
