"""Private standalone SM87 probe. Operates only on synthetic data."""
import hashlib
import os
from pathlib import Path
import shlex
import subprocess

HERE = Path(__file__).resolve().parent
T13 = HERE.parent/'fused13/t13'
T7 = HERE.parent/'round7/bench'
PIN = '1f48d0c2dfbd2677bfd728649b71ef49e93afa80'


def checked(path, digest):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError('Requalify '+path.name)
    return raw.decode()


def once(src, old, new):
    if src.count(old) != 1:
        raise ValueError('Recheck source for '+old)
    return src.replace(old,new)


def pair_dot(fast):
    # Keep one magnitude/sign decode. Apply it to two distinct activation vectors.
    start = fast.index('static __device__ __forceinline__ float shared_iq2_xxs(')
    src = fast[start:fast.index('\n}',start)+2]
    src = once(src,'float shared_iq2_xxs(', 'float2 pair_dot14(')
    src = once(src,'const int & kbx,', 'const block_q8_1 * second, const int & kbx,')
    src = once(src,'int sumi = 0;', 'int sumi = 0, other = 0;')
    line = '        sumi = ggml_cuda_dp4a(grid1, u1, sumi);'
    src = once(src,line,line+'''
        other = ggml_cuda_dp4a(grid0, get_int_b4(second[iqs/2].qs,k0), other);
        other = ggml_cuda_dp4a(grid1, get_int_b4(second[iqs/2].qs,k0+1), other);''')
    return once(src,'    return d * sumi;', '''    other = other * ls / 8;
    const float d2 = __half2float(bq2->d) * __low2float(second[iqs/2].ds);
    return make_float2(d * sumi, d2 * other);''')+'\n'


def build():
    repo = HERE.parents[1]/'llama.cpp'
    if subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip() != PIN:
        raise ValueError('Requalify upstream first')
    fast = checked(T13/'packed.cuh','d09278b5bf39c27ab76b2a7f22fdbe713d6218f949d5a479d2e3131a1ec9e362')
    original = checked(T7/'probe.cu','5d9858e6ce1e67c62aecb7cb6273bc0b439ad32eaacad0a8594d665e8287317b')
    prefix = original[:original.index('template<ggml_type type, class X, bool up>')]
    prefix = once(once(prefix,'tokens = 4','tokens = 5'),'#include "up.cuh"','')
    args = shlex.split((T7/'command').read_text())
    if args[-3:] != ['probe.cu','-o','probe'] or not any('sm_87' in f for f in args):
        raise ValueError('Unexpected compiler options')
    out = HERE/'bench'
    out.mkdir()
    header = fast+'\n'+pair_dot(fast)+(HERE/'group.cuh').read_text()
    (out/'fast.cuh').write_text(header)
    (out/'probe.cu').write_text(prefix+(HERE/'probe.inc').read_text())
    env = dict(os.environ,TMPDIR=str(out),CUDA_CACHE_PATH=str(out/'cache'))
    subprocess.run(args,cwd=out,check=True,env=env)
    print('Ready')


if __name__ == '__main__':
    build()
