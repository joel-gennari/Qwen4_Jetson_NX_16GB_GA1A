"""Offline checks for the frozen device probe and comparison rules."""
import hashlib
from pathlib import Path
import unittest

from build import checked, shared_dot
from score import qualified, score
from link import commands, dispatch


def fixture():
    rows = [f'resources {i} 100 {1536 if i == 2 else 0} 0' for i in range(3)]
    rows += [f'parity {i} {i*16384}' for i in (2, 3, 4)]
    rows += [f'timing {n} {j} 100 {98 if j else 200} {95 if n == 4 else 101}'
             for n in (2, 3, 4) for j in range(18)]
    return '\n'.join(rows + ['complete']) + '\n'


class Comparison(unittest.TestCase):
    def test_all_shapes_must_improve(self):
        rows = score(fixture())
        self.assertEqual([row[:4] for row in rows], [(2, 100, 98, 101), (3, 100, 98, 101), (4, 100, 98, 95)])
        self.assertEqual(qualified(rows), ['fixed'])

    def test_bad_samples(self):
        raw = fixture()
        for a, b in [('parity 2 32768', 'parity 2 123'), ('timing 3 4', 'timing 3 5'),
                     ('100 98', '0 98'), ('100 98', '100 nan'), ('100 98', 'inf 98'),
                     ('complete', ''), ('complete', 'complete\nextra'),
                     ('1536 0', '0 0'), ('timing 4 17 100 98 95\n', '')]:
            with self.subTest(a=a, b=b), self.assertRaises(ValueError):
                score(raw.replace(a, b, 1))

    def test_shared_selectors(self):
        stub = '''static __device__ __forceinline__ float select_iq2_xxs(const int & iqs) {
        const uint32_t mag=lut_iq2_xxs[idx];
        const uint32_t bits=0;
        const uint32_t flags=lookup ? flips7[low] : bits;
        const uint32_t perm=mag|flags;
        return perm;
}'''
        dot = shared_dot(stub)
        self.assertIn('table[idx]', dot)
        self.assertIn('table[256+low]', dot)
        self.assertNotIn('lookup', dot)
        with self.assertRaises(ValueError):
            shared_dot(stub.replace('lut_iq2_xxs', 'other'))

    def test_old_probe_digest(self):
        base = Path(__file__).resolve().parent.parent
        head = (base/'iq2/parity.cu').read_text().split('// One thread')[0]
        head = head.replace('"packed.cuh"', '"fast.cuh"').replace('"probe.cuh"', '"up.cuh"')
        body = checked(base/'round7/probe.inc', 'ded973906e3ebb969b10c1be0be04fada4b75f67c297770a35b4551caaf8ca61')
        self.assertTrue(body.startswith('template<ggml_type type, class X, bool up>'))
        self.assertEqual(hashlib.sha256((head + body).encode()).hexdigest(),
                         '5d9858e6ce1e67c62aecb7cb6273bc0b439ad32eaacad0a8594d665e8287317b')
        with self.assertRaises(ValueError):
            checked(base/'round7/probe.inc', '0'*64)


class PrivateBuild(unittest.TestCase):
    def test_only_specialized_call_replaced(self):
        text = """if (fusion.gate) {
        ggml_cuda_kernel_launch(mul_mat_vec_q_moe<type, rows_per_block, true, true>, launch_params,
            vx, vy, ids);
            return;
        }
        ggml_cuda_kernel_launch(mul_mat_vec_q_moe<type, rows_per_block, true>, launch_params, vx, vy, ids);
"""
        updated = dispatch(text)
        self.assertIn('if (fusion.gate)', updated)
        self.assertEqual(updated.count('fused2048<true>'), 1)
        self.assertIn('mul_mat_vec_q_moe<type, rows_per_block, true>', updated)
        with self.assertRaises(ValueError):
            dispatch(text + text)

    def test_fresh_command_paths(self):
        text = ('nvcc sm_87 -Ibase -c mmvq.cu -o mmvq.o\n'
                'g++ -shared -o base/candidate.so base/mmvq.o prior/mmq.o')
        cc, ld = commands(text, Path('base'), Path('new'))
        self.assertIn('-Inew', cc)
        self.assertEqual(ld[3:], ['new/candidate.so', 'new/mmvq.o', 'prior/mmq.o'])
        with self.assertRaises(ValueError):
            commands(text.replace('sm_87', 'sm_89'), Path('base'), Path('new'))
