from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import link


class Link(unittest.TestCase):
    def test_winner(self):
        path = link.HERE.parents[1]/'results/2026-12-12/lab-15/group15/probe.txt'
        data = link.score(path.read_text())
        self.assertEqual(link.winner(data),(4,8,2,2,0))
        for key,m,value in [((1,40,0),5,1.01), ((0,24,1),5,.951), ((0,24,0),4,.01)]:
            changed = dict(data)
            samples = list(changed[key])
            samples[m] = samples[0]*value
            changed[key] = samples
            with self.assertRaises(ValueError):
                link.winner(changed)

    def test_order(self):
        base = 'clustered2048<4, 1, 2>\n'*2 + link.ANCHOR + '\nreuse_down<GGML_TYPE_IQ2_XS, 4>\nfallback'
        src = link.dispatch(base,link.MODE)
        self.assertEqual(src.replace(link.LAUNCH,''),base)
        sequence = ['ggml_cuda_pool_alloc<int2> plan(ctx.pool(), 40);',
                    'plan14<<<1, 64, 0, stream>>>',
                    'grouped15<4, 8, 2, 2, 0><<<dim3(64, 8, 5), dim3(32, 4), 0, stream>>>',
                    'src1_q8_1.get()), plan.get(), ids_d','return;', 'reuse_down','fallback']
        indexes = [src.index(k) for k in sequence]
        self.assertEqual(indexes,sorted(indexes))
        self.assertEqual(src.count('CUDA_CHECK(cudaGetLastError());'),2)
        for forbidden in ('static ', 'cudaMalloc','cudaMemcpy','cudaFree','Synchronize'):
            self.assertNotIn(forbidden,link.LAUNCH)
        for bad in ('',base+base,src):
            with self.assertRaises(ValueError):
                link.dispatch(bad,link.MODE)
        with self.assertRaises(ValueError):
            link.dispatch(base,link.MODES[8])

    def test_guard(self):
        cpp = '''
#include <cassert>
#include <cstdint>
struct tensor {int type=2; int ne[2]={8,5}; bool contiguous=true; void *data=nullptr;};
struct device {int warp_size=32;};
struct backend {struct device devices[1];};
struct context {int device=0;};
struct args {tensor *gate;};
struct device_args {
    void *gate;
    int glu_op=3;
    bool shared_up=false,x_bias=false,gate_bias=false,x_scale=false,gate_scale=false;
};
int main() {
    alignas(4) char a[8]={},b[8]={};
    tensor src,gt,index;
    src.data=a;
    gt.data=b;
    tensor *src0=&src,*ids=&index;
    args host{&gt};
    args *fusion=&host;
    device_args fusion_local{b};
    const int *ids_d=index.ne;
    context ctx;
    auto ggml_cuda_info=[](){return backend{};};
    auto ggml_are_same_shape=[](tensor *,tensor *){return true;};
    auto ggml_is_contiguous=[](tensor *x){return x->contiguous;};
    int GGML_TYPE_IQ2_XXS=2, GGML_GLU_OP_SWIGLU=3;
    int ne00=2048,ne01=512,ne02=256,ne03=1,ne10=2048,ne12=5,ne13=1,ne0=512,ne3=1;
    int ncols_dst=5,nchannels_dst=8,nchannels_y=1,ids_stride=8,s01=8,s02=4096;
    int stride_col_y=64,stride_channel_dst=512,stride_col_dst=4096;
    auto eligible=[&](){
''' + link.LAUNCH.split(' {')[0] + '''
        return true;
        return false;
    };
    assert(eligible());
    ids_stride=9; assert(eligible());
    src.data=a+2; assert(!eligible()); src.data=a;
    fusion_local.gate=b+2; assert(!eligible()); fusion_local.gate=b;
    src.contiguous=false; assert(!eligible()); src.contiguous=true;
    gt.contiguous=false; assert(!eligible()); gt.contiguous=true;
    fusion_local.shared_up=true; assert(!eligible()); fusion_local.shared_up=false;
    fusion_local.x_bias=true; assert(!eligible()); fusion_local.x_bias=false;
    ncols_dst=4; assert(!eligible()); ncols_dst=5;
    s01=9; assert(!eligible()); s01=8;
    fusion=nullptr; assert(!eligible());
}
'''
        with TemporaryDirectory() as tmp:
            exe = Path(tmp)/'guard'
            subprocess.run(['c++','-std=c++17','-x','c++','-','-o',exe],input=cpp,text=True,check=True)
            subprocess.run([exe],check=True)

    def test_commands(self):
        base,stripe,out = map(Path,['down14/full','verify13/combined/mmq-few.o','group15/full'])
        text = (f'nvcc -I{base} -arch=sm_87 -DGGML_CUDA_USE_GRAPHS -c mmvq.cu -o mmvq.o\n'
                f'ld -o {base}/candidate.so {stripe} keep.o {base}/mmvq.o')
        cc,ld = link.commands(text,base,stripe,out)
        self.assertIn('-Igroup15/full',cc)
        self.assertEqual(ld,['ld','-o','group15/full/candidate.so',str(stripe),'keep.o','group15/full/mmvq.o'])
        for word in ('-DGGML_CUDA_USE_GRAPHS','sm_87',str(stripe),str(base/'mmvq.o'),str(base/'candidate.so')):
            with self.assertRaises(ValueError):
                link.commands(text.replace(word,'other'),base,stripe,out)

    def test_probe_inputs(self):
        with TemporaryDirectory() as tmp, patch.object(link,'kernel',return_value='body'), \
                patch.object(link,'fixture',return_value='test'):
            bench = Path(tmp)
            original = 'tokens = 4#include "up.cuh"template<ggml_type type, class X, bool up>'
            (bench/'fast.cuh').write_text('fast\nbody')
            (bench/'probe.cu').write_text('tokens = 5test')
            self.assertEqual(link.probe_header(bench,'fast',original),'body')
            for name in ('fast.cuh','probe.cu'):
                path = bench/name
                text = path.read_text()
                path.write_text(text+'!')
                with self.assertRaises(ValueError):
                    link.probe_header(bench,'fast',original)
                path.write_text(text)
