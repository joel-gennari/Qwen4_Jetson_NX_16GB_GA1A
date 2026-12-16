"""Build a private four-row library after a successful guarded probe."""
from hashlib import sha256
import json
import os
import shlex
import subprocess

from build import HERE, checked, fixture, four_rows, old, once, prior
from score import score

BASE = HERE.parent/'down72/full'
STRIPE = HERE.parent/'verify13/combined/mmq-few.o'
CONTROL = '        grouped15<4, 8, 2, 2, 0><<<dim3(64, 8, 5), dim3(32, 4), 0, stream>>>('
CANDIDATE = r'''        static thread_local bool first84 = true;
        if (first84) {
            std::fprintf(stderr,"GA1A_GROUP84 rows=4\n");
            first84 = false;
        }
        grouped84<4, 8, 2, 2, 0><<<dim3(32, 8, 5), dim3(32, 4), 0, stream>>>('''


def commands(text, out):
    cc, ld = map(shlex.split, text.splitlines())
    inc = '-I'+str(BASE)
    if (cc[-4:] != ['-c','mmvq.cu','-o','mmvq.o'] or cc.count(inc) != 1
            or not any('sm_87' in arg for arg in cc) or '-DGGML_CUDA_USE_GRAPHS' not in cc
            or ld.count(str(BASE/'mmvq.o')) != 1 or ld.count(str(STRIPE)) != 1
            or ld.count('-o') != 1 or ld[ld.index('-o')+1] != str(BASE/'candidate.so')):
        raise ValueError('Unexpected down72 graph toolchain')
    cc[cc.index(inc)] = '-I'+str(out)
    ld[ld.index(str(BASE/'mmvq.o'))] = str(out/'mmvq.o')
    ld[ld.index('-o')+1] = str(out/'candidate.so')
    return cc, ld


def qualify(results):
    if (any((results/name).read_text().strip() != '0' for name in ('build.exit','probe.exit','exit'))
            or (results/'probe.log').stat().st_size):
        raise ValueError('Check guarded exits')
    measured = score((results/'probe.txt').read_text())
    if not measured['eligible'] or measured != json.loads((results/'score.json').read_text()):
        raise ValueError('Probe failed or scores changed')


def header():
    bench = HERE/'bench'
    fast = checked(prior['T13']/'packed.cuh','d09278b5bf39c27ab76b2a7f22fdbe713d6218f949d5a479d2e3131a1ec9e362')
    original = checked(prior['T7']/'probe.cu','5d9858e6ce1e67c62aecb7cb6273bc0b439ad32eaacad0a8594d665e8287317b')
    prefix = original[:original.index('template<ggml_type type, class X, bool up>')]
    prefix = once(once(prefix,'tokens = 4','tokens = 5'),'#include "up.cuh"','')
    control = old['kernel'](fast)
    variant = four_rows(control)
    packed = (BASE/'packed.cuh').read_text()
    if (not packed.endswith(control) or (bench/'probe.cu').read_text() != prefix+fixture()
            or (bench/'fast.cuh').read_text() != fast+'\n'+control+'\n'+variant):
        raise ValueError('Probe and qualified source mismatch')
    return packed+'\n'+variant


def link():
    repo = HERE.parents[1]/'llama.cpp'
    if subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip() != prior['PIN']:
        raise ValueError('Requalify upstream')
    checked(BASE/'qualification.txt','18fb6fa95eb7244c849b888a5c12e4ac2758530ce6a0ec23a8ad1c9e4c4f4941')
    for directory, manifest in ((HERE,'inputs.sha256'), (BASE,'qualification.txt')):
        subprocess.run(['sha256sum','--quiet','-c',manifest],cwd=directory,check=True)
    if sha256(STRIPE.read_bytes()).hexdigest() != '47dc31d4689f58b32dd97d0434b69ca407e20fe318dbce1af87ddd6b8d90db87':
        raise ValueError('Requalify verify13')
    qualify(HERE/'results')
    out = HERE/'full'
    cmds = commands(checked(BASE/'commands.txt','abb5b1f3668ead26bfdcacd3c1c45537b95155c3384310d9fb18b06effb76992'),out)
    packed = header()
    src = once((BASE/'mmvq.cu').read_text(),CONTROL,CANDIDATE)
    out.mkdir()
    (out/'packed.cuh').write_text(packed)
    (out/'tile.cuh').write_bytes((BASE/'tile.cuh').read_bytes())
    (out/'mmvq.cu').write_text(src)
    (out/'commands.txt').write_text(''.join(shlex.join(cmd)+'\n' for cmd in cmds))
    env = dict(os.environ,TMPDIR=str(out),CUDA_CACHE_PATH=str(out/'cache'))
    for cmd in cmds:
        subprocess.run(cmd,cwd=out,env=env,check=True)
    names = ['packed.cuh','tile.cuh','mmvq.cu','mmvq.o','candidate.so']
    receipt = subprocess.check_output(['sha256sum',*names],cwd=out,text=True)
    (out/'qualification.txt').write_text(receipt)
    (out/'libggml-cuda.so.1').symlink_to('candidate.so')
    print(receipt,end='')


if __name__ == '__main__':
    link()
