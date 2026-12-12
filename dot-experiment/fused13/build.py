"""Build a standalone comparison against both qualified fused gate/up kernels."""
import hashlib
import os
from pathlib import Path
import shlex
import subprocess

HERE = Path(__file__).resolve().parent
FIVE = HERE.parent / 'five12/five'
T7 = HERE.parent / 'round7/bench'
PIN = '1f48d0c2dfbd2677bfd728649b71ef49e93afa80'


def checked(path, digest):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError('Requalify '+path.name)
    return raw.decode()


def once(src, old, new):
    if src.count(old) != 1:
        raise ValueError('Recheck source for '+old)
    return src.replace(old, new)


def kernel(fast):
    # Preserve the qualified dot product and warp reductions verbatim.
    start = fast.index('static __global__ void fused2048_five(')
    src = fast[start:fast.index('\n}', start)+2]
    src = once(src, 'void fused2048_five(', 'void clustered2048(')
    a = src.index('    const int lane =')
    b = src.index('    const int32_t id =', a)
    src = src[:a]+'''    constexpr bool local_tables = true;
    const int lane = threadIdx.x, token = blockIdx.z;
    const int row0 = 2 * (warps*blockIdx.x + threadIdx.y), route = blockIdx.y;
    ggml_cuda_pdl_sync();
    __shared__ uint32_t table[384];
    const int thread = threadIdx.y*32 + lane;
#pragma unroll
    for (int i=thread; i<384; i+=warps*32) {
        table[i] = i<256 ? lut_iq2_xxs[i] : flips7[i-256];
    }
    __syncthreads();
    // Whole warps beyond row 511 must reach the shared barrier first.
    if constexpr (256 % warps != 0) {
        if (row0 >= 512) return;
    }
''' + src[b:]
    src = once(src, '#pragma unroll 1', '#pragma unroll steps')
    return '''template<int warps, int blocks, int steps>
__launch_bounds__(warps*32, blocks)
''' + src + '\n'


def build():
    repo = HERE.parents[1] / 'llama.cpp'
    if subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip() != PIN:
        raise ValueError('Requalify upstream first')
    fast = checked(FIVE/'packed.cuh', '17336c8eabe04dacac3b09c1ece0386a21d46abdc104dcd5787a53b1450e644f')
    checked(FIVE/'mmvq.cu', 'cc96990979cb68fb9471162b0ccbc8a189647bdca27666e77e9335ebc5a0389c')
    original = checked(T7/'probe.cu', '5d9858e6ce1e67c62aecb7cb6273bc0b439ad32eaacad0a8594d665e8287317b')
    prefix = original[:original.index('template<ggml_type type, class X, bool up>')]
    prefix = once(prefix, 'tokens = 4', 'tokens = 5')
    prefix = once(prefix, '#include "up.cuh"', '')
    args = shlex.split((T7/'command').read_text())
    if args[-3:] != ['probe.cu','-o','probe'] or not any('sm_87' in f for f in args):
        raise ValueError('Unexpected compiler options')
    out = HERE/'bench'
    out.mkdir()
    (out/'fast.cuh').write_text(fast+'\n'+kernel(fast))
    (out/'probe.cu').write_text(prefix+(HERE/'probe.inc').read_text())
    env = dict(os.environ, TMPDIR=str(out), CUDA_CACHE_PATH=str(out/'cache'))
    subprocess.run(args,cwd=out,check=True,env=env)
    print('Ready')


if __name__ == '__main__':
    build()
