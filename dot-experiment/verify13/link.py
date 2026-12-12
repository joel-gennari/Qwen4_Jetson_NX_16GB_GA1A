"""Stack the qualified large projection on the isolated fused13 backend."""
import os
from pathlib import Path
import shlex
import subprocess
import sys

from build import HERE, PIN, T5, checked, fixture, once
from score import qualified, score
from fused13 import score as fused_score

FUSED = HERE.parent / 'fused13' / 't13'
MMQ = T5 / 't5'


def dispatch(src):
    src = once(src, '#include "single.cuh"', '#include "single.cuh"\n#include "stripe.cuh"')
    call = '            ggml_cuda_kernel_launch(single2048<4>, p, (const char *)src0->data, src1_q,'
    return once(src, call, '''            if (ne01==248320 && (ne1==4 || ne1==5)) {
                ggml_cuda_kernel_launch((stripe2048<1184,3>), p, (const char *)src0->data, src1_q,
                    (float *)dst->data, (int)ne1, (int)(nb1/sizeof(float)));
                return;
            }
''' + call)


def commands(text, out):
    cc, ld = map(shlex.split, text.splitlines())
    if (cc[-4:] != ['-c', 'mmvq.cu', '-o', 'mmvq.o'] or not any('sm_87' in f for f in cc)
            or ld.count('-o') != 1 or ld[ld.index('-o')+1] != str(FUSED/'candidate.so')
            or ld.count(str(FUSED/'mmvq.o')) != 1 or ld.count(str(MMQ/'mmq-few.o')) != 1):
        raise ValueError('Recheck fused13 backend commands')
    cc[cc.index('-I'+str(FUSED))] = '-I'+str(out)
    cc[-4:] = ['-c', 'mmq-few.cu', '-o', 'mmq-few.o']
    ld[ld.index(str(MMQ/'mmq-few.o'))] = str(out/'mmq-few.o')
    ld[ld.index('-o')+1] = str(out/'candidate.so')
    return cc, ld


def check_fused(base):
    receipt = base/'qualification.txt'
    names = sorted(line.split()[1] for line in receipt.read_text().splitlines())
    if names != ['candidate.so', 'mmvq.cu', 'mmvq.o', 'packed.cuh']:
        raise ValueError('Unexpected fused receipt')
    subprocess.run(['sha256sum', '--quiet', '-c', receipt.name], cwd=base, check=True)
    modes = fused_score.qualified(fused_score.score((base.parent/'probe.txt').read_text()))
    if modes != {4: (4,1,2), 5: (4,1,2)}:
        raise ValueError('Requalify fused13')
    # Pinned five12 sources transformed by fused13 for these two qualified modes.
    checked(base/'packed.cuh', 'd09278b5bf39c27ab76b2a7f22fdbe713d6218f949d5a479d2e3131a1ec9e362')
    checked(base/'mmvq.cu', '59adc02939cc591f5f124fcb70ac0452f1e237e654203bd586eb31e8a8d8fd5b')
    if (base/'packed.cuh').read_bytes() != (base.parent/'bench/fast.cuh').read_bytes():
        raise ValueError('Fused kernel differs from the experiment')


def link(log):
    if any((HERE/name).read_text().strip() != '0' for name in ('build.exit','probe.exit')) or (HERE/'probe.log').stat().st_size:
        raise ValueError('Check guarded probe exits and errors')
    if not qualified(score(log.read_text())):
        raise ValueError('Both large projections must qualify')
    repo = HERE.parents[1] / 'llama.cpp'
    if subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=repo, text=True).strip() != PIN:
        raise ValueError('Requalify upstream first')
    check_fused(FUSED)
    bench = HERE/'bench'
    if (bench/'probe.cu').read_text() != fixture():
        raise ValueError('Different probe source')
    checked(bench/'base.cuh', '731cbfa0f8a432f4db709b219e4a16330f668bd1fd15f7db6ac0fd4733954d46')
    single = checked(bench/'single.cuh', 'a67df6698928ab0b2425ec83cea047c10c80f9403d55ed074ee918c38dcc2874')
    stripe = checked(bench/'stripe.cuh', 'ba3af88962a8cb86c359a7dbaaaf38687ed84520e0049c3539d73d8b54174d36')
    source = checked(MMQ/'mmq-few.cu', '020800e41333b5e84493bfde780e77cab83546d71fd75f31a418c989395dc637')
    out = HERE/'combined'
    cmds = commands((FUSED/'commands.txt').read_text(), out)
    out.mkdir()
    (out/'single.cuh').write_text(single)
    (out/'stripe.cuh').write_text(stripe)
    (out/'mmq-few.cu').write_text(dispatch(source))
    (out/'commands.txt').write_text(''.join(shlex.join(cmd)+'\n' for cmd in cmds))
    env = dict(os.environ, TMPDIR=str(out), CUDA_CACHE_PATH=str(out/'cache'))
    for cmd in cmds:
        subprocess.run(cmd, cwd=out, check=True, env=env)
    names = ['single.cuh', 'stripe.cuh', 'mmq-few.cu', 'mmq-few.o', 'candidate.so']
    receipt = subprocess.check_output(['sha256sum', *names], cwd=out, text=True)
    (out/'qualification.txt').write_text(receipt)
    (out/'libggml-cuda.so.1').symlink_to('candidate.so')
    print(receipt, end='')


if __name__ == '__main__':
    link(Path(sys.argv[1]))
