import unittest
from pathlib import Path

from build import kernel
from score import score, qualified


def fixture():
    lines = [f'resources {i} 61 1536 0' for i in range(8)]
    for p in (0,1):
        for n in (5,4):
            lines.append(f'parity {p} {n} {n*8192*(1 if p else 6)}')
            row = ('100 98' if n==5 else '100 101') if p else '100 103 97 102 101 102 100'
            lines += [f'timing {p} {n} {i} {row}' for i in range(20 if p else 14)]
            if not p:
                lines.append(f'selected {n} 2')
    return '\n'.join(lines+['complete'])+'\n'


class Comparison(unittest.TestCase):
    def test_replay_gate(self):
        self.assertEqual(qualified(score(fixture())), {5:(6,1,1)})
        self.assertFalse(qualified(score(fixture().replace('100 103 97', '100 103 100'))))

    def test_invalid_records(self):
        for a,b in [('selected 5 2','selected 5 4'), ('100 98','100 0'), ('100 98','100 nan'),
                    ('timing 1 5 4','timing 1 5 3'), ('245760','1'), ('complete',''),
                    ('1536 0','128 0'), ('complete','complete\nextra')]:
            with self.subTest(a=a), self.assertRaises(ValueError):
                score(fixture().replace(a,b,1))

    def test_barrier_and_mapping(self):
        original = (Path(__file__).resolve().parents[1]/'round11/fused.cuh').read_text()
        source = kernel(original.replace('void fused2048(', 'void fused2048_five('))
        self.assertLess(source.index('__syncthreads()'), source.index('if (row0 >= 512)'))
        self.assertIn('token = blockIdx.z', source)
        self.assertIn('i+=warps*32', source)
        self.assertEqual(source[source.index('    const int32_t id ='):].replace('unroll steps','unroll 1').strip(),
                         original[original.index('    const int32_t id ='):].strip())
        for w in (4,6,8):
            indices = [2*(w*x+y)+k for x in range((256+w-1)//w)
                       for y in range(w) if w*x+y<256 for k in range(2)]
            self.assertEqual(indices, list(range(512)))


class Link(unittest.TestCase):
    def test_fused_only_and_shape_limits(self):
        from link import dispatch
        src = '''            ggml_cuda_kernel_launch(fused2048<true>, launch_params,
            ggml_cuda_kernel_launch(fused2048_five<true>, launch_params,
            ggml_cuda_kernel_launch(t7_down_five<type>, launch_params,
'''
        updated = dispatch(src, {5:(4,1,2)})
        self.assertIn('ncols_dst == 5', updated)
        self.assertNotIn('ncols_dst == 4', updated)
        self.assertIn('dim3(64, nchannels_dst, 5), dim3(32, 4)', updated)
        self.assertIn('clustered2048<4, 1, 2>', updated)
        self.assertEqual(updated.count('t7_down_five'), 1)
        self.assertIn('dim3(43, nchannels_dst, 4)', dispatch(src, {4:(6,1,1)}))
        with self.assertRaises(ValueError):
            dispatch(src, {3:(4,1,2)})
        with self.assertRaises(ValueError):
            dispatch(src*2, {4:(4,1,2)})

    def test_new_paths(self):
        from link import commands
        text = ('nvcc sm_87 -Ifive -c mmvq.cu -o mmvq.o\n'
                'g++ -shared -o five/candidate.so five/mmvq.o prior/mmq.o')
        cc, ld = commands(text, Path('five'), Path('t13'))
        self.assertIn('-It13', cc)
        self.assertEqual(ld[3:], ['t13/candidate.so', 't13/mmvq.o', 'prior/mmq.o'])
        with self.assertRaises(ValueError):
            commands(text.replace('sm_87','sm_89'), Path('five'), Path('t13'))
