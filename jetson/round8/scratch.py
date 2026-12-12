"""Build one standalone Q4_K probe with the pinned T5 compiler settings."""
from pathlib import Path
import hashlib
import os
import shlex
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
T5 = ROOT/'dot-experiment/next'
PIN = '1f48d0c2dfbd2677bfd728649b71ef49e93afa80'


def checked(path,digest):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest()!=digest:
        raise ValueError(f'Unexpected input {path.name}')
    return data.decode()


def candidate(source):
    # All weight accesses are done within each consuming warp. Scratch no
    # longer overlaps the 16 x 1184-byte weight tile. The final barrier stays.
    old = '''    float * scratch=(float *)s2048;
    if constexpr(!direct) __syncthreads();'''
    if source.count(old)!=1:
        raise ValueError('Expected T5 scratch hand-off')
    return source.replace('single2048(', 'separate2048(').replace(
        old, '    float * scratch=(float *)(s2048+16*pitch);')


def probe(source):
    start = source.index('            switch(mode)')
    end = source.index('        };',start)
    source = source[:start]+'''            if (mode==0) single2048<4><<<grid,threads,18944>>>(x,y,a,n,rows);
            else separate2048<4><<<grid,threads,20480>>>(x,y,b,n,rows);
'''+source[end:]
    source = source.replace('#include "single.cuh"', '#include "single.cuh"\n#include "separate.cuh"')
    source = source.replace('launch(-1,n)', 'launch(0,n)').replace('int i=0;i<6;i++','int i=1;i<=1;i++')
    source = source.replace('parity all six','parity scratch')
    return (source.replace('r=-1;r<7','r=-4;r<16').replace('float t[7]', 'float t[2]')
            .replace('j<7;j++','j<2;j++').replace('(j+r+7)%7','(j+r+4)%2')
            .replace('launch(m-1,4)','launch(m,4)'))


def build(out):
    if subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT/'llama.cpp',text=True).strip()!=PIN:
        raise ValueError('Requalify upstream first')
    single = checked(T5/'single.cuh','a67df6698928ab0b2425ec83cea047c10c80f9403d55ed074ee918c38dcc2874')
    driver = checked(T5/'probe.cu','b9331a87a43914a3e7f86fd3e4a42446a6d423b4bce45efae80730f30df94d0c')
    base = checked(T5/'bench/base.cuh','731cbfa0f8a432f4db709b219e4a16330f668bd1fd15f7db6ac0fd4733954d46')
    flags = shlex.split((T5/'bench/command').read_text())
    if flags[-3:]!=[str(T5/'probe.cu'),'-o','probe'] or not any('sm_87' in f for f in flags):
        raise ValueError('Recheck compiler arguments')
    out.mkdir()
    (out/'base.cuh').write_text(base)
    (out/'single.cuh').write_text(single)
    (out/'separate.cuh').write_text(candidate(single))
    (out/'probe.cu').write_text(probe(driver))
    env = dict(os.environ,TMPDIR=str(out),CUDA_CACHE_PATH=str(out/'cache'))
    subprocess.run(flags[:-3]+['probe.cu','-o','probe'],check=True,cwd=out,env=env)
    print('Ready')


if __name__=='__main__':
    build(Path(sys.argv[1]).resolve())
