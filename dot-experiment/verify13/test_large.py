import unittest

from build import fixture
from score import score, qualified


class LargeProbe(unittest.TestCase):
    def test_fixture(self):
        src = fixture()
        for part in ('rng(121313)', 'n : {4,5}', 'stripe2048<1184,3>', 'single2048<4>'):
            self.assertIn(part, src)
        self.assertNotIn('65536', src)

    def test_screen(self):
        rows = []
        for n in (4, 5):
            rows.append(f'parity {n} {n*248320}')
            rows.extend(f'timing {n} {r} 100 98' for r in range(20))
        text = '\n'.join(rows + ['complete'])
        self.assertTrue(qualified(score(text)))
        self.assertFalse(qualified(score(text.replace('100 98', '100 99', 20))))
        self.assertFalse(qualified({4: (100, 97)}))
        for old, new in [('parity', 'fail'), ('timing 4 0', 'timing 4 1'),
                         ('100 98', 'nan 98'), ('100 98', '100 0'),
                         ('complete', ''), ('complete', 'complete\nextra')]:
            with self.assertRaises(ValueError):
                score(text.replace(old, new, 1))


class CombinedTests(unittest.TestCase):
    def test_restrict_shape(self):
        from link import dispatch, T5
        src = (T5/'build.py').read_text()
        patched = dispatch(src)
        self.assertIn('ne01==248320 && (ne1==4 || ne1==5)', patched)
        self.assertEqual(patched.count('stripe2048<1184,3>'), 1)
        self.assertIn('single2048<4>', patched)
        with self.assertRaises(ValueError):
            dispatch(src+src)

    def test_link_only_mmq(self):
        from link import FUSED, MMQ, HERE, commands
        text = (f'nvcc sm_87 -I{FUSED} -c mmvq.cu -o mmvq.o\n'
                f'g++ -o {FUSED}/candidate.so {FUSED}/mmvq.o {MMQ}/mmq-few.o')
        out = HERE/'combined'
        cc, ld = commands(text, out)
        self.assertEqual(cc[-4:], ['-c','mmq-few.cu','-o','mmq-few.o'])
        self.assertEqual(ld[2:], [str(out/'candidate.so'), str(FUSED/'mmvq.o'), str(out/'mmq-few.o')])
        with self.assertRaises(ValueError):
            commands(text.replace('sm_87','sm_89'), out)
