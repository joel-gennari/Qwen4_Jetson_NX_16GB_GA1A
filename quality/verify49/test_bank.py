"""Local integrity and hand-written mutation checks. No generated code runs."""
from collections import Counter
from math import gcd
import unittest

from quality.verify49.bank import CASES, _EXPECTED, grade


BY_ID = {case['id']: case for case in CASES}


class SyntheticBank(unittest.TestCase):
    def test_balance_and_boundary(self):
        self.assertEqual(len(CASES), 16)
        self.assertEqual(len({c['question'] for c in CASES}), 16)
        self.assertEqual(set(BY_ID), set(_EXPECTED))
        self.assertEqual(Counter((c['split'], c['skill']) for c in CASES),
                         {(split, skill): 2 for split in ('dev', 'fresh')
                          for skill in ('general', 'design-critique', 'frontend', 'ux-writing')})
        for case in CASES:
            self.assertEqual(set(case), {'id', 'split', 'skill', 'question'})
            self.assertFalse(case['question'].startswith('/'))

    def test_strict_outputs(self):
        for key, correct in _EXPECTED.items():
            case = BY_ID[key]
            with self.subTest(key=key):
                self.assertEqual(grade(case, correct), [])
                self.assertEqual(grade(case, '\n' + correct + '\n'), [])
                for wrapped in ('```text\n' + correct + '\n```', '**' + correct + '**',
                                '`' + correct + '`', '"' + correct + '"'):
                    self.assertEqual(grade(case, wrapped), ['format'])
                for bad in ('', correct[:-1], 'Extra\n' + correct, correct + '\nExtra'):
                    self.assertTrue(grade(case, bad))
        self.assertEqual(grade(BY_ID['maps'], 'Traffic is offline. Saved map'), ['format'])

    def test_wrong_and_unsupported_claims(self):
        for key, wrong, failure in [
            ('museum', 'NNYY', 'evidence'), ('shelf', 'FTTT', 'evidence'),
            ('mix', 'BCD', 'evidence'), ('lift', 'C', 'evidence'),
            ('digest', 'Pause weekly digest', 'copy'), ('stamp', '3 stamps • 1 more for reward', 'copy'),
            ('locker', 'Ready for pickup\nCollect {parcel_id} now.', 'copy'),
            ('maps', 'Saved map\nTraffic is offline.', 'copy'),
            ('cabins', 'MATCH|2 open', 'result'), ('tram', 'HIGH\n<b>3 stops</b>', 'result'),
            ('motto', _EXPECTED['motto'].replace('N&amp;E', 'N&amp;'), 'snippet'),
            ('thermometer', _EXPECTED['thermometer'].replace('≤', '&le;'), 'snippet'),
            ('thermometer', _EXPECTED['thermometer'].replace(' T ', '  T '), 'snippet'),
        ]:
            with self.subTest(key=key):
                self.assertEqual(grade(BY_ID[key], wrong), [failure])

    def test_independent_counts(self):
        cache = []
        for entry in 'ADAFDBFEB':
            if entry in cache:
                cache.remove(entry)
            cache = [entry] + cache[:2]
        self.assertEqual(_EXPECTED['rack'], '/'.join(cache))
        pixels = set()
        for start, end in ((8, 14), (3, 6), (5, 10), (17, 17), (14, 15)):
            pixels.update(range(start, end + 1))
        missing = min(set(range(4, 18)) - pixels)
        self.assertEqual(_EXPECTED['region'], f'{len(pixels)},{missing}')
        width, height = 840, 1260
        divisor = gcd(width, height)
        self.assertEqual(_EXPECTED['portrait'],
                         f'.strip{{aspect-ratio:{width//divisor}/{height//divisor};max-width:{width//2}px}}')
        columns = max(n for n in range(1, 10) if 116*n + 12*(n-1) <= 620)
        self.assertEqual(_EXPECTED['thumbs'],
                         f'.gallery{{grid-template-columns:repeat({columns},1fr);gap:12px}}')
        have = 6 - 4 + 1
        self.assertEqual(_EXPECTED['stamp'], f'{have} stamps • {4-have} more for {{reward}}')
