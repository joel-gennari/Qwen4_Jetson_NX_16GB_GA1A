"""Link only independently qualified fused layouts against five12."""
import hashlib
import os
from pathlib import Path
import shlex
import subprocess
import sys

from build import HERE, FIVE, PIN, T7, checked, kernel, once
from score import VARIANTS, qualified, score


def dispatch(src, selected):
    # Reuse the existing checks for type, fusion, dimensions, routes and strides.
    for n, layout in selected.items():
        if n not in (4, 5) or layout not in VARIANTS:
            raise ValueError('Unsupported fused specialization')
        w, blocks, steps = layout
        old = 'fused2048_five' if n == 5 else 'fused2048'
        anchor = f'            ggml_cuda_kernel_launch({old}<true>, launch_params,'
        launch = f'''            if (ncols_dst == {n}) {{
                const ggml_cuda_kernel_launch_params clustered_params(
                    dim3({(256+w-1)//w}, nchannels_dst, {n}), dim3(32, {w}), 0, stream);
                ggml_cuda_kernel_launch((clustered2048<{w}, {blocks}, {steps}>), clustered_params,
                    vx, static_cast<const block_q8_1 *>(vy), ids, fusion.gate, dst,
                    stride_row_x, stride_col_y, stride_col_dst, stride_channel_x, stride_channel_dst, ids_stride);
                return;
            }}
'''
        src = once(src, anchor, launch + anchor)
    return src


def commands(text, base, out):
    cc, ld = map(shlex.split, text.splitlines())
    if (cc[-4:] != ['-c', 'mmvq.cu', '-o', 'mmvq.o'] or not any('sm_87' in f for f in cc)
            or cc.count('-I'+str(base)) != 1 or ld.count(str(base/'mmvq.o')) != 1
            or ld[ld.index('-o')+1] != str(base/'candidate.so')):
        raise ValueError('Recheck five12 toolchain')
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


def probe_header(fast, original, bench):
    expected = fast+'\n'+kernel(fast)
    prefix = original[:original.index('template<ggml_type type, class X, bool up>')]
    prefix = once(once(prefix, 'tokens = 4', 'tokens = 5'), '#include "up.cuh"', '')
    if ((bench/'fast.cuh').read_text() != expected
            or (bench/'probe.cu').read_text() != prefix+(HERE/'probe.inc').read_text()):
        raise ValueError('Probe source changed')
    return expected


def build(log):
    selected = qualified(score(log.read_text()))
    if not selected:
        raise ValueError('No layout passed both comparisons')
    if any((HERE/name).read_text().strip() != '0' for name in ('build.exit','probe.exit')) or (HERE/'probe.log').stat().st_size:
        raise ValueError('Check guarded probe exits and errors')
    repo = HERE.parents[1]/'llama.cpp'
    if subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip() != PIN:
        raise ValueError('Requalify upstream first')
    fast = checked(FIVE/'packed.cuh', '17336c8eabe04dacac3b09c1ece0386a21d46abdc104dcd5787a53b1450e644f')
    src = checked(FIVE/'mmvq.cu', 'cc96990979cb68fb9471162b0ccbc8a189647bdca27666e77e9335ebc5a0389c')
    if (digest(FIVE/'mmvq.o') != '6778f90207881d3b825740ef1db0cee8496fcd88784b1042945342173227febd'
            or digest(FIVE/'candidate.so') != '6a4b2c9807777e4eabbb1130b1b679e8b3d1433bac9b46984a9cfe256c07f826'):
        raise ValueError('Unexpected five12 object or library')
    original = checked(T7/'probe.cu', '5d9858e6ce1e67c62aecb7cb6273bc0b439ad32eaacad0a8594d665e8287317b')
    header = probe_header(fast, original, HERE/'bench')
    out = HERE/'t13'
    cmds = commands((FIVE/'commands.txt').read_text(), FIVE, out)
    print('Qualified', selected, flush=True)
    out.mkdir()
    (out/'packed.cuh').write_text(header)
    (out/'mmvq.cu').write_text(dispatch(src, selected))
    (out/'commands.txt').write_text(''.join(shlex.join(cmd)+'\n' for cmd in cmds))
    env = dict(os.environ, TMPDIR=str(out), CUDA_CACHE_PATH=str(out/'cache'))
    for cmd in cmds:
        subprocess.run(cmd, cwd=out, check=True, env=env)
    receipt = ''.join(digest(out/name)+'  '+name+'\n'
                      for name in ('packed.cuh','mmvq.cu','mmvq.o','candidate.so'))
    (out/'qualification.txt').write_text(receipt)
    (out/'libggml-cuda.so.1').symlink_to('candidate.so')
    print(receipt, end='')


if __name__ == '__main__':
    build(Path(sys.argv[1]))
