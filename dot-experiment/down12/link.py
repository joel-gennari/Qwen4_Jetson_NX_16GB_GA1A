"""Link only qualified IQ2 down kernels into an isolated T11 shared-selector build."""
import hashlib
import os
from pathlib import Path
import shlex
import subprocess
import sys

from build import HERE, PIN, T7, checked, kernel, once
from score import KINDS, MODES, SHAPES, qualified, score

BASE = HERE.parent / 'round11' / 't11'


def choices(rows):
    modes = {}
    for kind in KINDS:
        eligible = [MODES.index(name)+1 for name in qualified(rows, kind)]
        if eligible:
            modes[kind] = min(eligible, key=lambda m: sum(rows[kind, n][m] for n in SHAPES))
    if not modes:
        raise ValueError('No kernel qualified')
    return modes


def dispatch(src, modes):
    # The caller already checks the dimensions, routes, fusion and warp size.
    anchor = '                    ggml_cuda_kernel_launch((t7_down<type, false>), launch_params, vx, vy, ids, dst,'
    branch = ''
    for kind, m in modes.items():
        if kind not in KINDS or m not in (1, 2, 3):
            raise ValueError('Unknown type or mode')
        branch += f'''                    if constexpr (type == GGML_TYPE_IQ2_{kind.upper()}) {{
                        const ggml_cuda_kernel_launch_params grouped_params(
                            dim3(nrows_x / 16, nchannels_dst, ncols_dst), dim3(32, 8), 0, stream);
                        ggml_cuda_kernel_launch((grouped_down<type, {m}>), grouped_params, vx, vy, ids, dst,
                            stride_row_x, stride_col_y, stride_col_dst, stride_channel_x,
                            stride_channel_y, stride_channel_dst, ids_stride);
                        return;
                    }}
'''
    return once(src, anchor, branch + anchor)


def commands(text, base, out):
    cc, ld = map(shlex.split, text.splitlines())
    if (cc[-4:] != ['-c', 'mmvq.cu', '-o', 'mmvq.o'] or not any('sm_87' in f for f in cc)
            or cc.count('-I'+str(base)) != 1 or ld.count(str(base/'mmvq.o')) != 1
            or ld[ld.index('-o')+1] != str(base/'candidate.so')):
        raise ValueError('Recheck T11 build commands')
    cc[cc.index('-I'+str(base))] = '-I'+str(out)
    ld[ld.index(str(base/'mmvq.o'))] = str(out/'mmvq.o')
    ld[ld.index('-o')+1] = str(out/'candidate.so')
    return cc, ld


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024*1024), b''):
            h.update(block)
    return h.hexdigest()


def build(log):
    modes = choices(score(log.read_text()))
    print('Selected', modes, flush=True)
    repo = HERE.parents[1] / 'llama.cpp'
    if subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=repo, text=True).strip() != PIN:
        raise ValueError('Requalify upstream first')
    packed = checked(BASE/'packed.cuh', '65401f0a02ce955cd1662464f3aa22217703383f2bcc58c5fab943e1b13fdcbe')
    src = checked(BASE/'mmvq.cu', 'e9ad7ecaf7a16baad56a0386180f0a6943d2d3f3aab8a761afae3ca55aca4fec')
    if digest(BASE/'candidate.so') != 'f08a7897258211343886d4fa1155b2e03fb2cc11d2e0ebc55238ae5d1282b37e':
        raise ValueError('Unverified T11 library')
    bench = HERE / 'bench'
    fast = checked(bench/'fast.cuh', '39b3cdf1fedf1c18b4cafedd3e9a6960596022d280c8bf0f4204903c0d82c277')
    checked(bench/'up.cuh', '0b9b23bdac835c0b1e041523d3b0cb4d8a177c2f6fb5c1ac2222ce4fca615177')
    original = checked(T7/'probe.cu', '5d9858e6ce1e67c62aecb7cb6273bc0b439ad32eaacad0a8594d665e8287317b')
    prefix = original[:original.index('template<ggml_type type, class X, bool up>')]
    down = kernel(fast)
    if not packed.startswith(fast) or (bench/'probe.cu').read_text() != prefix + down + (HERE/'probe.inc').read_text():
        raise ValueError('Different probe source')
    out = HERE / 't12'
    cmds = commands((BASE/'commands.txt').read_text(), BASE, out)
    out.mkdir()
    (out/'packed.cuh').write_text(packed+'\n'+down)
    (out/'mmvq.cu').write_text(dispatch(src, modes))
    (out/'commands.txt').write_text(''.join(shlex.join(cmd)+'\n' for cmd in cmds))
    env = dict(os.environ, TMPDIR=str(out), CUDA_CACHE_PATH=str(out/'cache'))
    for cmd in cmds:
        print('Building', Path(cmd[cmd.index('-o')+1]).name, flush=True)
        subprocess.run(cmd, cwd=out, check=True, env=env)
    receipt = ''.join(digest(out/name) + '  ' + name + '\n'
                      for name in ('packed.cuh', 'mmvq.cu', 'mmvq.o', 'candidate.so'))
    (out/'qualification.txt').write_text(receipt)
    (out/'libggml-cuda.so.1').symlink_to('candidate.so')
    print(receipt, end='')


if __name__ == '__main__':
    build(Path(sys.argv[1]))
