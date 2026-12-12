"""Regenerate the qualified synthetic probe with new device-side pairing variants."""
import hashlib
import os
from pathlib import Path
import runpy
import shlex
import subprocess

from score import MODES

HERE = Path(__file__).resolve().parent
OLD = HERE.parent/'group14'
HASHES = {
    'build.py':'7e60ac7e16bf6fa8d579880df2696d7d20f7f9a7fa5c7d10a11126102d13a322',
    'group.cuh':'11e9b59375f808f67ee4a3b711327981deaecdc4e5fede7fcc78cd6d712bb80e',
    'probe.inc':'26413f5e78b1184a1da171227a33a138391ebce0132c52c9ae06c66a18fd3708',
}
for name, sha in HASHES.items():
    if hashlib.sha256((OLD/name).read_bytes()).hexdigest() != sha:
        raise ValueError('Recheck group14 '+name)
prior = runpy.run_path(str(OLD/'build.py'))
once, checked = prior['once'], prior['checked']


def dot15(src):
    # Encode the parity bit once when arithmetic replaces the sign table.
    src = once(src,'        const uint32_t flags=table[256+low];','''        const uint32_t bits = low | ((__popc(low)&1u)<<7);
        const uint32_t flags = kind==1 ? (((bits&85u)*0x104104u)&0x04040404u)
                                        | (((bits&170u)*0x820820u)&0x40404040u)
                                       : table[256+low];''')
    # Two adjacent 66-byte blocks are 33 aligned words. Shift by 16 or 32 bits.
    a = src.index('    const int q2 = get_int_b2(')
    b = src.index('    int sumi =',a)
    src = src[:a]+'''    int q2;
    uint32_t aux32;
    if constexpr (kind==2) {
        const auto * words = static_cast<const uint32_t *>(vbq) + (kbx/2)*33 + (kbx&1)*16 + iqs;
        const uint32_t shift = (1u+(kbx&1))*16u;
        q2    = __funnelshift_rc(words[0],words[1],shift);
        aux32 = __funnelshift_rc(words[1],words[2],shift);
    } else {
        q2 = get_int_b2(bq2->qs,iqs);
        aux32 = get_int_b2(bq2->qs,iqs+1);
    }
    const uint8_t * aux8 = (const uint8_t *) &q2;
''' + src[b:]
    return 'template<int kind>\n'+src.replace('shared_iq2_xxs(','single15(').replace('pair_dot14(','double15(')


def kernel(fast):
    start = fast.index('static __device__ __forceinline__ float shared_iq2_xxs(')
    single = dot15(fast[start:fast.index('\n}',start)+2])
    pair = dot15(prior['pair_dot'](fast))
    src = (OLD/'group.cuh').read_text()
    src = once(src,'template<int warps, int resident, int steps>',
               'template<int warps, int resident, int steps, int kind, bool ballot>')
    src = once(src,'void grouped14(', 'void grouped15(')
    src = once(src, 'const int2 * plan,', 'const int2 * plan, const int32_t * ids, int gap,')
    a = src.index('    const int2 entry =')
    b = src.index('    if (entry.y == -2)',a)
    c = src.index('    __shared__ uint32_t table',b)
    d = src.index('    const int kqs =',c)
    src = src[:a]+'''    const int2 entry = ballot ? vote15(ids,gap,token,route) : plan[token*8+route];
    constexpr int entries = kind == 1 ? 256 : 384;
    __shared__ uint32_t table[entries];
#pragma unroll
    for (int j = threadIdx.y*32 + lane; j < entries; j += warps*32)
        table[j] = j < 256 ? lut_iq2_xxs[j] : flips7[j-256];
    __syncthreads();
'''+src[b:c].replace(' // block-uniform before the barrier','')+src[d:]
    src = src.replace('shared_iq2_xxs(', 'single15<kind>(').replace('pair_dot14(', 'double15<kind>(')
    return '\n'.join([(HERE/'inline.cuh').read_text(),single,pair,src])


def fixture():
    src = (OLD/'probe.inc').read_text()
    src = once(once(src,'modes14 = 5','modes14 = 10'),'141218','151219')
    src = once(src,'auto launch =','cudaStream_t stream;\n    CHECK(cudaStreamCreateWithFlags(&stream,cudaStreamNonBlocking));\n    auto capture =')
    src = once(src,'dim3(32,4)>>>','dim3(32,4),0,stream>>>')
    a = src.index('        // Rebuild')
    b = src.index('    int perm[40]',a)
    modes = [','.join(map(str,m)) for m in MODES]
    launch = []
    for i,(mode,params) in enumerate(zip(modes,MODES),1):
        setup = '' if params[-1] else 'plan14<<<1,64,0,stream>>>(ids,gap,plan); '
        launch.append(f'            case {i}: {setup}grouped15<{mode}><<<dim3(64,routes,tokens),dim3(32,4),0,stream>>>(x,y,plan,ids,gap,x+bank,dst,stride,sy,rows14*routes,rows14*stride,rows14); break;')
    src = src[:a]+'''        switch(mode) {
'''+'\n'.join(launch)+'''
        }
    };
    cudaGraphExec_t exec[2][modes14];
    for (int pad=0;pad<2;++pad) for (int m=0;m<modes14;++m) {
        cudaGraph_t graph;
        CHECK(cudaStreamBeginCapture(stream,cudaStreamCaptureModeRelaxed));
        capture(m,pad);
        CHECK(cudaStreamEndCapture(stream,&graph));
        CHECK(cudaGraphInstantiate(&exec[pad][m],graph,nullptr,nullptr,0));
        CHECK(cudaGraphDestroy(graph));
    }
    auto launch = [&](int m,bool padded) {
        CHECK(cudaGraphLaunch(exec[padded][m],0));
    };
''' + src[b:]
    src = once(src,'    CHECK(cudaFree(dst));','''    for (auto & row : exec) for (auto graph : row) CHECK(cudaGraphExecDestroy(graph));
    CHECK(cudaStreamDestroy(stream));
    CHECK(cudaFree(dst));''')
    a = src.index('    resources14(1,')
    b = src.index('    for (int pass=',a)
    return src[:a]+''.join(f'    resources14({i},grouped15<{m}>);\n' for i,m in enumerate(modes,1))+src[b:]


def build():
    repo = HERE.parents[1]/'llama.cpp'
    if subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip() != prior['PIN']:
        raise ValueError('Requalify upstream')
    fast = checked(prior['T13']/'packed.cuh','d09278b5bf39c27ab76b2a7f22fdbe713d6218f949d5a479d2e3131a1ec9e362')
    original = checked(prior['T7']/'probe.cu','5d9858e6ce1e67c62aecb7cb6273bc0b439ad32eaacad0a8594d665e8287317b')
    prefix = original[:original.index('template<ggml_type type, class X, bool up>')]
    prefix = once(once(prefix,'tokens = 4','tokens = 5'),'#include "up.cuh"','')
    args = shlex.split((prior['T7']/'command').read_text())
    if args[-3:] != ['probe.cu','-o','probe'] or not any('sm_87' in f for f in args):
        raise ValueError('Unexpected toolchain')
    out = HERE/'bench'
    out.mkdir()
    (out/'fast.cuh').write_text(fast+'\n'+kernel(fast))
    (out/'probe.cu').write_text(prefix+fixture())
    env = dict(os.environ,TMPDIR=str(out),CUDA_CACHE_PATH=str(out/'cache'))
    subprocess.run(args,cwd=out,env=env,check=True)
    print('Ready')


if __name__ == '__main__':
    build()
