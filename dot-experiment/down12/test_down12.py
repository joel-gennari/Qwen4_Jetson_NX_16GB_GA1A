"""Offline validation of generated dot functions, row order and scoring gates."""
import unittest

from build import shared_dot
from score import KINDS, SHAPES, score, qualified


def fixture():
    rows = [f'resources {k} {m} 60 {s} 0' for k, words in zip(KINDS, (128, 256))
            for m, s in enumerate((0, 0, 4*words, 20*words))]
    rows += [f'parity {k} {n} {98304*n}' for k in KINDS for n in SHAPES]
    rows += [f'timing {k} {n} {r} 100 {99 if r else 222} {96 if n == 4 else 100} {93 if k == "s" else 102}'
             for k in KINDS for n in SHAPES for r in range(20)]
    return '\n'.join(rows+['complete'])+'\n'


class Probe(unittest.TestCase):
    def test_qualification(self):
        result = score(fixture())
        self.assertEqual(result['xs', 4], (100, 99, 96, 102))
        self.assertEqual(qualified(result, 'xs'), ['grouped'])
        self.assertEqual(qualified(result, 's'), ['grouped', 'both'])

    def test_bad_records(self):
        for earlier, replacement in [('512 0', '0 0'), ('5120 0', '1024 0'),
                                     ('parity xs 2 196608', 'parity xs 2 1'),
                                     ('timing s 3 5', 'timing s 3 6'),
                                     ('100 99', 'nan 99'), ('100 99', '100 -2'),
                                     ('100 99', '100'), ('100 99', '100 inf'),
                                     ('complete', ''), ('complete', 'complete\nextra')]:
            with self.subTest(value=earlier), self.assertRaises(ValueError):
                score(fixture().replace(earlier, replacement, 1))

    def test_staging(self):
        for kind, signs, idx in [('iq2_xs', 128, 'q2[l0/2] & 511'),
                                 ('iq2_s', 256, 'qs[l0/2] | ((qh << (8-l0)) & 0x300)')]:
            src = f'''template<bool lookup>
static __device__ __forceinline__ float select_{kind}(const int & iqs) {{
        const uint32_t mag=lut_{kind}[{idx}];
        const uint32_t low=0;
        const uint32_t bits=low;
        const uint32_t flags=lookup ? flips7[low] : bits;
        const uint32_t perm=mag|flags;
        return perm;
}}'''
            dot = shared_dot(src, kind)
            self.assertIn('iqs, const uint32_t * table)', dot)
            self.assertIn(f'all_tables ? table[{signs} + ({idx})] : lut_{kind}[{idx}]', dot)
            self.assertIn('flags=table[low]', dot)
            self.assertNotIn('lookup', dot)
            with self.assertRaises(ValueError):
                shared_dot(src.replace('lut_', 'raw_'), kind)

    def test_row_coverage(self):
        for n in SHAPES:
            pairs = [(z, 16*x + 2*y + side)
                     for x in range(128) for y in range(8) for side in range(2) for z in range(n)]
            self.assertEqual(sorted(pairs), [(i, j) for i in range(n) for j in range(2048)])


class Link(unittest.TestCase):
    def test_select_per_type(self):
        from link import choices
        rows = score(fixture())
        self.assertEqual(choices(rows), {'xs': 1, 's': 3})
        rows['xs', 2] = (100, 101, 102, 103)
        self.assertEqual(choices(rows), {'s': 3})
        rows['s', 3] = (100, 101, 102, 103)
        with self.assertRaises(ValueError):
            choices(rows)

    def test_narrow_dispatch(self):
        from link import dispatch
        original = '                    ggml_cuda_kernel_launch((t7_down<type, false>), launch_params, vx, vy, ids, dst,'
        updated = dispatch(original, {'xs': 2})
        self.assertTrue(updated.endswith(original))
        self.assertIn('type == GGML_TYPE_IQ2_XS)', updated)
        self.assertNotIn('type == GGML_TYPE_IQ2_S)', updated)
        self.assertIn('dim3(nrows_x / 16, nchannels_dst, ncols_dst), dim3(32, 8)', updated)
        self.assertIn('grouped_down<type, 2>', updated)
        with self.assertRaises(ValueError):
            dispatch(original*2, {'s': 3})

    def test_private_commands(self):
        from pathlib import Path
        from link import commands
        text = ('nvcc sm_87 -Ibase -c mmvq.cu -o mmvq.o\n'
                'g++ -shared -o base/candidate.so base/mmvq.o prior/mmq.o')
        cc, ld = commands(text, Path('base'), Path('new'))
        self.assertIn('-Inew', cc)
        self.assertEqual(ld[3:], ['new/candidate.so', 'new/mmvq.o', 'prior/mmq.o'])
        with self.assertRaises(ValueError):
            commands(text.replace('sm_87', 'sm_89'), Path('base'), Path('new'))
