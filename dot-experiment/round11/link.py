"""Build a private T11 backend from the fastest qualified fused kernel."""
import hashlib
import os
from pathlib import Path
import shlex
import subprocess
import sys

from build import HERE, PIN, T7, checked, once, shared_dot
from score import qualified, score

BASE = T7.parent / 't7'


def dispatch(source):
    start = source.index('        ggml_cuda_kernel_launch(mul_mat_vec_q_moe<type, rows_per_block, true, true>')
    end = source.index('            return;', start)
    return once(source, source[start:end], '''            static_assert(rows_per_block == 2);
            ggml_cuda_kernel_launch(fused2048<true>, launch_params,
                vx, static_cast<const block_q8_1 *>(vy), ids, fusion.gate, dst,
                stride_row_x, stride_col_y, stride_col_dst, stride_channel_x, stride_channel_dst, ids_stride);
''')


def commands(text, base, out):
    cc, ld = map(shlex.split, text.splitlines())
    if (cc[-4:] != ['-c', 'mmvq.cu', '-o', 'mmvq.o'] or not any('sm_87' in f for f in cc)
            or ld[ld.index('-o')+1] != str(base/'candidate.so')):
        raise ValueError('Recheck backend commands')
    cc[cc.index('-I'+str(base))] = '-I'+str(out)
    ld[ld.index(str(base/'mmvq.o'))] = str(out/'mmvq.o')
    ld[ld.index('-o')+1] = str(out/'candidate.so')
    return cc, ld


def build(log):
    rows = score(log.read_text())
    if 'shared' not in qualified(rows) or any(row[3] >= row[2] for row in rows):
        raise ValueError('Shared selectors did not qualify or did not win all shapes')
    repo = HERE.parents[1] / 'llama.cpp'
    if subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=repo, text=True).strip() != PIN:
        raise ValueError('Requalify upstream first')
    fast = checked(BASE/'packed.cuh', '39b3cdf1fedf1c18b4cafedd3e9a6960596022d280c8bf0f4204903c0d82c277')
    src = checked(BASE/'mmvq.cu', '57b44ff8c84272ce9b729fc1700b53832394b74b4de671a58344a3c811ebb8e7')
    kernel = shared_dot(fast) + (HERE/'fused.cuh').read_text()
    if kernel not in (HERE/'bench/probe.cu').read_text():
        raise ValueError('Different probe source')
    out = HERE / 't11'
    cmds = commands((BASE/'commands.txt').read_text(), BASE, out)
    out.mkdir()
    (out/'packed.cuh').write_text(fast + '\n' + kernel)
    (out/'mmvq.cu').write_text(dispatch(src))
    (out/'commands.txt').write_text(''.join(shlex.join(cmd)+'\n' for cmd in cmds))
    env = dict(os.environ, TMPDIR=str(out), CUDA_CACHE_PATH=str(out/'cache'))
    for cmd in cmds:
        print('Building', Path(cmd[cmd.index('-o')+1]).name, flush=True)
        subprocess.run(cmd, cwd=out, check=True, env=env)
    report = ''.join(hashlib.sha256((out/name).read_bytes()).hexdigest() + '  ' + name + '\n'
                     for name in ('packed.cuh', 'mmvq.cu', 'candidate.so'))
    (out/'qualification.txt').write_text(report)
    (out/'libggml-cuda.so.1').symlink_to('candidate.so')
    print(report, end='')


if __name__ == '__main__':
    build(Path(sys.argv[1]))
