from pathlib import Path
import unittest
from link import ANCHOR, BASE, commands, dispatch, qualify


class Backend(unittest.TestCase):
    def test_gate(self):
        data={(seed,k,n):[100]*7+[70 if k!='xxs' else 101,91]
              for seed in (0,1) for k in ('xs','s','xxs') for n in (24,40)}
        qualify(data)
        data[1,'xs',40][7]=102
        with self.assertRaises(ValueError):
            qualify(data)
        data[1,'xs',40][7]=70
        for k in ('xs','s'):
            data[1,k,24][7]=90
        with self.assertRaises(ValueError):
            qualify(data)

    def test_dispatch(self):
        src='#include "packed.cuh"\n'+ANCHOR
        out=dispatch(src)
        self.assertTrue(out.endswith(ANCHOR))
        self.assertEqual(out.count('down71<'),2)
        self.assertNotIn('IQ2_XXS',out)
        for arg in ('IQ2_S,8,1,0,2','IQ2_XS,8,1,0,2','stride_col_y == 128','stride_col_dst == 16384',
                    'ne02 == 256','!fusion_local.gate','(64,40)','(32,8)','== 870',' & 3u'):
            self.assertIn(arg,out)
        with self.assertRaises(ValueError):
            dispatch(src+src)

    def test_path(self):
        s=f'nvcc -I{BASE} sm_87 -DGGML_CUDA_USE_GRAPHS -c mmvq.cu -o mmvq.o\ng++ {BASE}/mmvq.o -o {BASE}/candidate.so'
        cc,ld=commands(s,Path('new'))
        self.assertIn('-Inew',cc)
        self.assertEqual(ld,['g++','new/mmvq.o','-o','new/candidate.so'])
        with self.assertRaises(ValueError):
            commands(s.replace('sm_87','sm_80'),Path('new'))
