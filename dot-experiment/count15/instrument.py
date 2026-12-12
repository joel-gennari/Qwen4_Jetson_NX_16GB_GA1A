"""Patch only kernel entry counters and host markers into a private group15 build."""
import os
from pathlib import Path
import shlex
import subprocess
import sys

HERE = Path(__file__).resolve().parent
BASE = HERE.parent/'group15/full'
sys.path.insert(0,str(BASE.parent))
from link import STRIPE, checked, commands, digest, once, prior

NAMES = ('pair_routes','reuse_down','plan14','grouped15')
DECL = '''#include <cstdio>
static __device__ unsigned int q4_entries15[4] = {};
'''


def entry(idx):
    return '''
    if ((blockIdx.x | blockIdx.y | blockIdx.z | threadIdx.x | threadIdx.y | threadIdx.z) == 0) {
        const unsigned int serial = atomicAdd(q4_entries15+IDX, 1u);
        printf("q4_entry15 IDX %u\\n", serial);
    }'''.replace('IDX',str(idx))


def patch(header, src):
    if 'q4_entries15' in header or 'q4_host15' in src:
        raise ValueError('Already instrumented')
    for idx,name in enumerate(NAMES):
        start = 'static __global__ void '+name+'('
        if header.count(start) != 1:
            raise ValueError('Unexpected kernel '+name)
        pos = header.index(') {',header.index(start))+3
        header = header[:pos]+entry(idx)+header[pos:]
    for name in NAMES[::2]:
        launch = '        '+name+'<<<1, 64, 0, stream>>>'
        marker = '        std::fprintf(stderr, "q4_host15 '+name+'\\n");\n'
        src = once(src,launch,marker+launch)
    return DECL+header,src


def main():
    repo = HERE.parents[1]/'llama.cpp'
    if subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip() != prior['PIN']:
        raise ValueError('Requalify upstream')
    receipt = checked(BASE/'qualification.txt','b92eea1c60f8b5a9f1e295fbc22d3f27cc929626ab648b6ef8fa5338b9aafc18')
    for line in receipt.splitlines():
        expected,name = line.split()
        if digest(BASE/name) != expected:
            raise ValueError('Requalify '+name)
    if digest(STRIPE) != '47dc31d4689f58b32dd97d0434b69ca407e20fe318dbce1af87ddd6b8d90db87':
        raise ValueError('Requalify verify13')
    text = checked(BASE/'commands.txt','f87bc7500b45d0cfba30a604c1f419b0077d690036745963725fda6e00eaa6ca')
    out = HERE/'instrumented'
    cmds = commands(text,BASE,STRIPE,out)
    fast,src = patch((BASE/'packed.cuh').read_text(),(BASE/'mmvq.cu').read_text())
    out.mkdir()
    (out/'packed.cuh').write_text(fast)
    (out/'mmvq.cu').write_text(src)
    (out/'commands.txt').write_text(''.join(shlex.join(cmd)+'\n' for cmd in cmds))
    env = dict(os.environ,TMPDIR=str(out),CUDA_CACHE_PATH=str(out/'cache'))
    for cmd in cmds:
        subprocess.run(cmd,cwd=out,check=True,env=env)
    hashes = ''.join(digest(out/name)+'  '+name+'\n'
                     for name in ('packed.cuh','mmvq.cu','mmvq.o','candidate.so'))
    (out/'qualification.txt').write_text(hashes)
    (out/'libggml-cuda.so.1').symlink_to('candidate.so')
    print(hashes,end='')


if __name__ == '__main__':
    main()
