import unittest

import build
from score import WEIGHTS, pairs, score


def log(change=None):
    lines = ['resources 0 64 1536 0', 'resources 1 64 1536 8']
    for seed in range(2):
        for n in (0, *WEIGHTS, 40):
            for skew in range(1 + int(n in WEIGHTS)):
                lines.append(f'parity {seed} {n} {skew} {pairs(n, skew)} 20480')
                if n:
                    timing = 100 if n == 40 else 95
                    if change and change[1] == 24 and n == 16:
                        timing = 90  # The weighted gate still passes.
                    if change == (seed, n, skew):
                        timing += 1
                    for r in range(20):
                        lines.append(f'timing {seed} {n} {skew} {r} 100 {timing}')
    return '\n'.join(lines + ['complete'])


class Group84(unittest.TestCase):
    def test_launch(self):
        src = build.fixture()
        self.assertEqual(src.count('plan14<<<'), 2)
        self.assertIn('grouped15<4,8,2,2,0><<<dim3(64,routes,tokens),dim3(32,4)', src)
        self.assertIn('grouped84<4,8,2,2,0><<<dim3(32,routes,tokens),dim3(32,4)', src)
        self.assertIn('!std::isfinite(ref[i]) || std::memcmp(&ref[i],&test[i]', src)
        self.assertIn('841219 + pass*313', src)
        self.assertIn('r=-10; r<20;', src)
        self.assertIn('(r+10+pass+j)%modes14', src)
        self.assertIn('i<8; ++i) launch(m,false)', src)

    def test_rows(self):
        # Supply only the source anchors required by the pinned dot builders.
        fast = """static __device__ __forceinline__ float shared_iq2_xxs(const int & kbx,
    const int q2 = get_int_b2(
    int sumi = 0;
        const uint32_t flags=table[256+low];
        sumi = ggml_cuda_dp4a(grid1, u1, sumi);
    return d * sumi;
}"""
        control = build.old['kernel'](fast)
        variant = build.four_rows(control)
        self.assertEqual(variant.count('step<2; ++step'), 2)
        self.assertEqual(variant.count('i<4; ++i'), 2)
        self.assertIn('lane < 4) out[lane] = 0.f', variant)
        self.assertIn('row0 = 4*(blockIdx.x*warps+threadIdx.y)', variant)
        self.assertEqual(variant.count('write14(out,up,g); write14(out+2,up+2,g+2);'), 2)
        self.assertIn('write14(second,up2,g2); write14(second+2,up2+2,g2+2);', variant)
        for blocks, width in ((64, 2), (32, 4)):
            rows = [width*(4*b+w)+i for b in range(blocks) for w in range(4) for i in range(width)]
            self.assertEqual(rows, list(range(512)))

    def test_thresholds(self):
        result = score(log())
        self.assertTrue(result['eligible'])
        self.assertEqual(result['comparisons'], 491520)
        self.assertEqual(result['resources'][1]['local'], 8)
        for seed in (0, 1):
            for n, skew in ((16, 0), (24, 0), (24, 1), (40, 0)):
                with self.subTest(seed=seed, n=n, skew=skew):
                    self.assertFalse(score(log((seed, n, skew)))['eligible'])

    def test_incomplete(self):
        for text in (log().replace('20480', '20479', 1),
                     log().replace('parity 0 0 0 14', 'parity 0 0 0 15'),
                     log().replace('timing 1 40 0 19', 'timing 1 40 0 18'),
                     log().replace('100 95', '100 0', 1),
                     log().removesuffix('complete'), log() + '\nextra'):
            with self.assertRaises(ValueError):
                score(text)
