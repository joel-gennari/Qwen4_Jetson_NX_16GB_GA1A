"""Regenerate the qualified grouped15 control and vary only rows per warp."""
from hashlib import sha256
import os
from pathlib import Path
import runpy
import shlex
import subprocess

from score import MODES

HERE = Path(__file__).resolve().parent
OLD = HERE.parent / 'group15'
for name, digest in (
    ('build.py', 'cf7912ab436d915b6a6debc1bad27acee57ea557f66d4445f97704cbad870bf5'),
    ('inline.cuh', '432a6c611739bbf7fcd7138566f6c7def91c24d092086e43de90d8b8ef0159a8'),
):
    if sha256((OLD/name).read_bytes()).hexdigest() != digest:
        raise ValueError('Recheck group15 ' + name)
old = runpy.run_path(str(OLD/'build.py'))
once, checked, prior = old['once'], old['checked'], old['prior']
if MODES[4] != (4,8,2,2,0):
    raise ValueError('Recheck group15 mode 5')


def four_rows(header):
    # Clone just the kernel. Each half uses the original pair reduction and stores.
    src = header[header.index('template<int warps, int resident, int steps, int kind, bool ballot>'):]
    src = once(src, 'void grouped15(', 'void grouped84(')
    src = once(src, 'row0 = 2*', 'row0 = 4*')
    src = once(src, 'lane < 2', 'lane < 4')
    for name in ('up','g','up2','g2'):
        src = once(src, name+'[2] = {}', name+'[4] = {}')
    if src.count('i<2; ++i') != 2 or src.count('write14(out,up,g);') != 2:
        raise ValueError('Recheck row loops')
    src = src.replace('i<2; ++i', 'i<4; ++i')
    src = src.replace('write14(out,up,g);','write14(out,up,g); write14(out+2,up+2,g+2);')
    return once(src, 'write14(second,up2,g2);',
                'write14(second,up2,g2); write14(second+2,up2+2,g2+2);')


def fixture():
    src = old['fixture']()
    src = once(src, 'modes14 = 10', 'modes14 = 2')
    src = once(src, '151219', '841219')
    src = once(src, 'r=-modes14;', 'r=-10;')
    src = once(src, '(r+modes14+(pass ? modes14-j : j))%modes14', '(r+10+pass+j)%modes14')
    launch = next(line for line in src.splitlines() if 'case 5: plan14' in line)
    a, b = src.index('        if (mode == 0)'), src.index('    };\n    cudaGraphExec_t')
    control = once(launch, 'case 5:', 'case 0:')
    variant = once(once(launch, 'case 5:', 'case 1:'), 'grouped15<', 'grouped84<')
    variant = once(variant, 'dim3(64,routes,tokens)', 'dim3(32,routes,tokens)')
    src = src[:a]+'        switch(mode) {\n'+control+'\n'+variant+'\n        }\n'+src[b:]
    a, b = src.index('    resources14(0,'), src.index('    for (int pass=')
    return src[:a]+'''    resources14(0,grouped15<4,8,2,2,0>);
    resources14(1,grouped84<4,8,2,2,0>);
'''+src[b:]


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
    header = old['kernel'](fast)
    out = HERE/'bench'
    out.mkdir()
    (out/'fast.cuh').write_text(fast+'\n'+header+'\n'+four_rows(header))
    (out/'probe.cu').write_text(prefix+fixture())
    env = dict(os.environ,TMPDIR=str(out),CUDA_CACHE_PATH=str(out/'cache'))
    subprocess.run(args,cwd=out,env=env,check=True)
    print('Ready')


if __name__ == '__main__':
    build()
