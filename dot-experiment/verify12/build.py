"""Build the isolated stripe-copy probe against the pinned T5 fixture."""
import hashlib
import os
from pathlib import Path
import shlex
import subprocess

HERE = Path(__file__).resolve().parent
T5 = HERE.parent / 'next'
PIN = '1f48d0c2dfbd2677bfd728649b71ef49e93afa80'
VARIANTS = ((1184, 2), (1168, 2), (1184, 3), (1184, 4))


def checked(path, digest):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f'Requalify {path.name}')
    return data.decode()


def once(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f'Recheck T5 source near {old}')
    return source.replace(old, new)


def probe(source):
    start = source.index('            switch(mode)')
    end = source.index('        };', start)
    cases = ['            switch(mode) {',
             '                case 0: single2048<4><<<grid,threads,18944>>>(x,y,a,n,rows); break;']
    for index, (pitch, blocks) in enumerate(VARIANTS, 1):
        cases.append(f'                case {index}: stripe2048<{pitch},{blocks}>'
                     f'<<<grid,threads,{pitch*16}>>>(x,y,b,n,rows); break;')
    source = source[:start] + '\n'.join(cases) + '\n            }\n' + source[end:]
    for old, new in (
        ('#include "single.cuh"', '#include "single.cuh"\n#include "stripe.cuh"'),
        ('launch(-1,n)', 'launch(0,n)'), ('int i=0;i<6;i++', 'int i=1;i<=4;i++'),
        ('parity all six', 'parity four stripes'), ('r=-1;r<7', 'r=-5;r<20'),
        ('float t[7]', 'float t[5]'), ('j<7;j++', 'j<5;j++'),
        ('(j+r+7)%7', '((r>=0 && (r/5)%2 ? 4-j : j)+r+5)%5'),
        ('launch(m-1,4)', 'launch(m,4)'),
        ('    return 0;', '    puts("complete");\n    return 0;'),
    ):
        source = once(source, old, new)
    return source


def build():
    repo = HERE.parents[1] / 'llama.cpp'
    if subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=repo, text=True).strip() != PIN:
        raise ValueError('Requalify upstream first')
    single = checked(T5/'single.cuh', 'a67df6698928ab0b2425ec83cea047c10c80f9403d55ed074ee918c38dcc2874')
    driver = checked(T5/'probe.cu', 'b9331a87a43914a3e7f86fd3e4a42446a6d423b4bce45efae80730f30df94d0c')
    base = checked(T5/'bench/base.cuh', '731cbfa0f8a432f4db709b219e4a16330f668bd1fd15f7db6ac0fd4733954d46')
    flags = shlex.split((T5/'bench/command').read_text())
    if flags[-3:] != [str(T5/'probe.cu'), '-o', 'probe'] or not any('sm_87' in f for f in flags):
        raise ValueError('Recheck compiler arguments')
    out = HERE/'bench'
    out.mkdir()
    (out/'base.cuh').write_text(base)
    (out/'single.cuh').write_text(single)
    (out/'stripe.cuh').write_bytes((HERE/'stripe.cuh').read_bytes())
    (out/'probe.cu').write_text(probe(driver))
    env = dict(os.environ, TMPDIR=str(out), CUDA_CACHE_PATH=str(out/'cache'))
    subprocess.run(flags[:-3]+['-Xptxas=-v', 'probe.cu', '-o', 'probe'], check=True, cwd=out, env=env)
    print('Ready')


if __name__ == '__main__':
    build()
