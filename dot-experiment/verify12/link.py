"""Link a qualified four-column Q4_K kernel in a fresh private backend."""
import argparse
import hashlib
import os
from pathlib import Path
import shlex
import subprocess

from build import HERE, PIN, T5, VARIANTS, checked, once, probe
from score import ARMS, qualified, score

T11 = HERE.parent / 'round11' / 't11'
MMQ = T5 / 't5'


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(2**20), b''):
            h.update(chunk)
    return h.hexdigest()


def choose(data):
    eligible = qualified(data)
    if not eligible:
        raise ValueError('No variant cleared 1% on every shape')
    return min(eligible, key=lambda i: max(row[i]/row[0] for row in data))


def dispatch(source, pitch, blocks):
    source = once(source, '#include "single.cuh"', '#include "single.cuh"\n#include "stripe.cuh"')
    start = '            const auto p=ggml_cuda_kernel_launch_params(dim3(ne01/16), dim3(32,4), 18944, stream);'
    return once(source, start, f'''            if (ne1==4) {{
                const auto p=ggml_cuda_kernel_launch_params(dim3(ne01/16), dim3(32,4), {16*pitch}, stream);
                ggml_cuda_kernel_launch((stripe2048<{pitch},{blocks}>), p, (const char *)src0->data, src1_q,
                    (float *)dst->data, (int)ne1, (int)(nb1/sizeof(float)));
                return;
            }}
''' + start)


def commands(text, out, mmvq):
    cc, ld = map(shlex.split, text.splitlines())
    if (cc[-4:] != ['-c', 'mmvq.cu', '-o', 'mmvq.o'] or not any('sm_87' in f for f in cc)
            or ld.count('-o') != 1 or ld[ld.index('-o')+1] != str(T11/'candidate.so')
            or ld.count(str(T11/'mmvq.o')) != 1 or ld.count(str(MMQ/'mmq-few.o')) != 1):
        raise ValueError('Recheck T11 backend commands')
    cc[cc.index('-I'+str(T11))] = '-I'+str(out)
    cc[-4:] = ['-c', 'mmq-few.cu', '-o', 'mmq-few.o']
    ld[ld.index(str(T11/'mmvq.o'))] = str(mmvq)
    ld[ld.index(str(MMQ/'mmq-few.o'))] = str(out/'mmq-few.o')
    ld[ld.index('-o')+1] = str(out/'candidate.so')
    return cc, ld


def check_down(path):
    pairs = [line.split() for line in (path/'qualification.txt').read_text().splitlines()]
    if sorted(name for _, name in pairs) != ['candidate.so', 'mmvq.cu', 'mmvq.o', 'packed.cuh']:
        raise ValueError('Unexpected down qualification files')
    for expected, name in pairs:
        if digest(path/name) != expected:
            raise ValueError('Different down build')


def link(log, down):
    winner = choose(score(log.read_text()))
    pitch, blocks = VARIANTS[winner-1]
    repo = HERE.parents[1] / 'llama.cpp'
    if subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=repo, text=True).strip() != PIN:
        raise ValueError('Requalify upstream first')
    bench = HERE / 'bench'
    driver = checked(T5/'probe.cu', 'b9331a87a43914a3e7f86fd3e4a42446a6d423b4bce45efae80730f30df94d0c')
    single = checked(bench/'single.cuh', 'a67df6698928ab0b2425ec83cea047c10c80f9403d55ed074ee918c38dcc2874')
    checked(bench/'base.cuh', '731cbfa0f8a432f4db709b219e4a16330f668bd1fd15f7db6ac0fd4733954d46')
    stripe = (HERE/'stripe.cuh').read_text()
    if (bench/'stripe.cuh').read_text() != stripe or (bench/'probe.cu').read_text() != probe(driver):
        raise ValueError('Probe source mismatch')
    source = checked(MMQ/'mmq-few.cu', '020800e41333b5e84493bfde780e77cab83546d71fd75f31a418c989395dc637')
    checked(T11/'mmvq.cu', 'e9ad7ecaf7a16baad56a0386180f0a6943d2d3f3aab8a761afae3ca55aca4fec')
    checked(T11/'packed.cuh', '65401f0a02ce955cd1662464f3aa22217703383f2bcc58c5fab943e1b13fdcbe')
    if digest(T11/'mmvq.o') != 'a7fc97d6a01ba875743074ee3caa4dd4659a4c54b6c74897b2d54ab01fead1f4':
        raise ValueError('Requalify T11')
    if down:
        check_down(down)
    mmvq = (down or T11)/'mmvq.o'
    out = HERE/('combined' if down else 't12')
    cmds = commands((T11/'commands.txt').read_text(), out, mmvq)
    out.mkdir()
    (out/'single.cuh').write_text(single)
    (out/'stripe.cuh').write_text(stripe)
    (out/'mmq-few.cu').write_text(dispatch(source, pitch, blocks))
    (out/'commands.txt').write_text(''.join(shlex.join(cmd)+'\n' for cmd in cmds))
    env = dict(os.environ, TMPDIR=str(out), CUDA_CACHE_PATH=str(out/'cache'))
    print('Selected', ARMS[winner], 'mmvq digest', digest(mmvq), flush=True)
    for cmd in cmds:
        subprocess.run(cmd, cwd=out, check=True, env=env)
    report = ''.join(digest(out/name)+'  '+name+'\n' for name in
                     ('single.cuh', 'stripe.cuh', 'mmq-few.cu', 'mmq-few.o', 'candidate.so'))
    (out/'qualification.txt').write_text(report)
    (out/'libggml-cuda.so.1').symlink_to('candidate.so')
    print(report, end='')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('log', type=Path)
    parser.add_argument('--down', type=Path)
    args = parser.parse_args()
    link(args.log, args.down.resolve() if args.down else None)
