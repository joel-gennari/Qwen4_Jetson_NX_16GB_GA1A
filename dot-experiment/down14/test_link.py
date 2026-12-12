from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import link


class Link(unittest.TestCase):
    def test_dispatch_preserves_fallback(self):
        original = 'iq1_gate<4,2,2>();\nclustered2048<4,1,2>();\n'+link.ANCHOR+'\n    mul_mat_vec_q_switch_type(args);'
        result = link.dispatch(original,{'xs':2,'s':0})
        self.assertEqual(result.replace(link.LAUNCH,''),original)
        self.assertEqual(result.count('reuse_down<GGML_TYPE_IQ2_XS, 4>'),1)
        for test in ('ids_d && src0->type == GGML_TYPE_IQ2_XS','ne00 == 512','ne01 == 2048','ne02 == 256',
                     'ncols_dst == 5','nchannels_dst == 8','nchannels_y == 8','ids_stride >= 8',
                     'ids_stride <= INT32_MAX/5','warp_size == 32'):
            self.assertIn(test,link.LAUNCH)
        for field in ('gate','shared_up','x_bias','gate_bias','x_scale','gate_scale'):
            self.assertIn('!fusion_local.'+field,link.LAUNCH)
        for choice in ({},{'xs':2,'s':2},{'xs':3,'s':0},{'xs':1,'s':0}):
            with self.assertRaises(ValueError):
                link.dispatch(original,choice)
        for bad in ('',original*2,result):
            with self.assertRaises(ValueError):
                link.dispatch(bad,{'xs':2,'s':0})

    def test_stream_order_and_shape(self):
        launch = link.LAUNCH
        sequence = ['ggml_cuda_pool_alloc<int2> plan(ctx.pool(), 40);',
                    'pair_routes<<<1, 64, 0, stream>>>(ids_d, int(ids_stride), plan.get());',
                    'reuse_down<GGML_TYPE_IQ2_XS, 4><<<dim3(256, 40), dim3(32, 4), 0, stream>>>',
                    'src1_q8_1.get()), ids_d, plan.get()', 'return;']
        indices = [launch.index(s) for s in sequence]
        self.assertEqual(indices,sorted(indices))
        self.assertEqual(launch.count('CUDA_CHECK(cudaGetLastError());'),2)
        for forbidden in ('static ', 'cudaMalloc', 'cudaFree', 'cudaMemcpy', 'Synchronize'):
            self.assertNotIn(forbidden,launch)

    def test_compile_and_link(self):
        base,stripe,out = map(Path,['iq13/full','verify13/combined/mmq-few.o','down14/full'])
        text = (f'nvcc -I{base} -arch=sm_87 -DGGML_CUDA_USE_GRAPHS -c mmvq.cu -o mmvq.o\n'
                f'ld -o {base}/candidate.so {stripe} unchanged.o {base}/mmvq.o')
        cc,ld = link.commands(text,base,stripe,out)
        self.assertIn('-Idown14/full',cc)
        self.assertEqual(ld,['ld','-o','down14/full/candidate.so',str(stripe),'unchanged.o','down14/full/mmvq.o'])
        for word in ('-DGGML_CUDA_USE_GRAPHS','sm_87',str(stripe),str(base/'mmvq.o'),str(base/'candidate.so')):
            with self.assertRaises(ValueError):
                link.commands(text.replace(word,'other'),base,stripe,out)

    def test_check_probe_inputs(self):
        with TemporaryDirectory() as tmp, patch.object(link,'source',return_value='expected'), \
                patch.object(link,'dot',side_effect=lambda fast,kind:kind):
            bench = Path(tmp)
            (bench/'fast.cuh').write_text('fast')
            (bench/'probe.cu').write_text('expected')
            self.assertTrue(link.probe_header(bench,'fast','orig').startswith('iq2_xsiq2_s'))
            for name in ('fast.cuh','probe.cu'):
                path = bench/name
                text = path.read_text()
                path.write_text(text+'!')
                with self.assertRaises(ValueError):
                    link.probe_header(bench,'fast','orig')
                path.write_text(text)
