import unittest
from link import ANCHOR, dispatch, winners
from score import TYPES, MODES


class Backend72(unittest.TestCase):
    def test_generation(self):
        src='#include "packed.cuh"\n'+ANCHOR
        out=dispatch(src,dict(xs=7,xxs=1,s=12))
        self.assertTrue(out.endswith(ANCHOR))
        self.assertEqual(out.count('static thread_local bool first72'),3)
        self.assertEqual(out.count('pair_routes<<<'),3)
        self.assertIn('down71<GGML_TYPE_IQ2_S,2,1,0,4><<<dim3(128,40)',out)
        self.assertIn('GA1A_DOWN72 xxs mode=1\\n',out)
        for k in TYPES:
            result=dispatch(src,{k:7})
            self.assertEqual(result.count('GA1A_DOWN72 '),1)
            self.assertEqual(result.count('down71<'),1)
            for key in ('== 870','stride_col_y == 128','stride_col_dst == 16384','ncols_dst == 5'):
                self.assertIn(key,result)
        for bad in ({},{'xs':0},{'other':9},{'s':len(MODES)+1}):
            with self.assertRaises(ValueError):
                dispatch(src,bad)

    def test_weighted(self):
        data={(p,k,n):[100]+[75]*len(MODES) for p in (0,1) for k in TYPES for n in (24,40)}
        self.assertEqual(winners(data),dict(xs=7,xxs=1,s=7))
        data[1,'xs',24]=[100]*(1+len(MODES))
        data[1,'xxs',24]=[100]*(1+len(MODES))
        with self.assertRaises(ValueError):
            winners(data)
