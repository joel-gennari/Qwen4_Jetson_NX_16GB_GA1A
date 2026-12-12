import unittest

from score import score, qualified, measurements


class HcProbe(unittest.TestCase):
    def test_reduced_stages_keep_unit_order(self):
        for w in range(4):
            pinned = [2*w + 8*i + u for i in range(4) for u in range(2)]
            candidate = [2*w] + [2*w + 8*((i+1)//2) + (i+1)%2 for i in range(7)]
            self.assertEqual(candidate, pinned)

    def test_copy_schedule_and_partial_tile(self):
        chunks = [lane + 32*j for j in range(9) for lane in range(32)
                  if lane + 32*j < 16*17]
        self.assertEqual(chunks, list(range(272)))
        for block in range(17):
            for c in chunks:
                row = min(16*block + c//17, 259)
                self.assertLessEqual(row*8704 + 31*272 + 16*(c%17) + 16, 260*8704)
                self.assertLessEqual(7*16*272 + c*16 + 16, 34816)
        self.assertEqual(sum(16*b+r < 260 for b in range(17) for r in range(16)), 260)

    def test_screen(self):
        lines = ['resident 1 2']
        for n in (4, 5):
            lines.append(f'parity {n} {8320*n}')
            lines.extend(f'timing {n} {r} 40 36' for r in range(20))
        text = '\n'.join(lines + ['complete'])
        self.assertTrue(qualified(score(text)))
        observed = text.replace('resident 1 2','resident 2 4')
        self.assertEqual(measurements(observed), ('resident 2 4',score(text)))
        with self.assertRaisesRegex(ValueError,'Recheck block residency'):
            score(observed)
        self.assertFalse(qualified(score(text.replace('40 36', '40 37', 20))))
        self.assertFalse(qualified({4: (40, 30)}))
        for old, new in [('resident 1 2', 'resident 1 1'), ('33280', '33279'),
                         ('timing 5 0', 'timing 5 1'), ('40 36', 'nan 36'),
                         ('40 36', '40 0'), ('complete', ''), ('complete', 'complete\nextra')]:
            with self.assertRaises(ValueError):
                score(text.replace(old, new, 1))
