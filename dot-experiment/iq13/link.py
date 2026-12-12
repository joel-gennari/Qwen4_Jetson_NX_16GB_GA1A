"""Layer qualified IQ1_M layouts on the traced fused13 + verify13 candidate."""
import hashlib
import os
from pathlib import Path
import shlex
import subprocess
import sys

from build import FIVE, HERE, PIN, T7, checked, once, program, reference
from score import VARIANTS, qualified, score

FUSED = HERE.parent/'fused13/t13'
COMBINED = HERE.parent/'verify13/combined'
ANCHOR = '''    if (has_fusion) {
        ggml_cuda_kernel_launch(mul_mat_vec_q_moe<type, rows_per_block, true>, launch_params,'''


def dispatch(src, selected):
    if not selected:
        raise ValueError('No IQ1_M layout passed both comparisons')
    branch = '''    if constexpr (type == GGML_TYPE_IQ1_M) {
        if (fusion.gate && !fusion.shared_up && !fusion.x_bias && !fusion.gate_bias &&
            !fusion.x_scale && !fusion.gate_scale && fusion.glu_op == GGML_GLU_OP_SWIGLU &&
            warp_size == 32 && ncols_x == 2048 && nrows_x == 512 && nchannels_dst == 8 && nchannels_y.z == 1) {
            static_assert(rows_per_block == 2);
'''
    for n, layout in selected.items():
        if n not in (4, 5) or layout not in VARIANTS:
            raise ValueError('Unprobed IQ1_M specialization')
        w, steps, mode = layout
        branch += f'''            if (ncols_dst == {n}) {{
                const ggml_cuda_kernel_launch_params iq1_params(
                    dim3({256//w}, nchannels_dst, {n}), dim3(32, {w}), 0, stream);
                ggml_cuda_kernel_launch((iq1_gate<{w}, {steps}, {mode}>), iq1_params,
                    vx, static_cast<const block_q8_1 *>(vy), ids, fusion.gate, dst,
                    stride_row_x, stride_col_y, stride_col_dst, stride_channel_x, stride_channel_dst, ids_stride);
                return;
            }}
'''
    return once(src, ANCHOR, branch+'        }\n    }\n'+ANCHOR)


def commands(fused_text, combined_text, fused, combined, out):
    cc, _ = map(shlex.split, fused_text.splitlines())
    _, ld = map(shlex.split, combined_text.splitlines())
    include = '-I'+str(fused)
    if (cc[-4:] != ['-c','mmvq.cu','-o','mmvq.o'] or not any('sm_87' in f for f in cc)
            or cc.count(include) != 1 or ld.count(str(fused/'mmvq.o')) != 1
            or ld.count(str(combined/'mmq-few.o')) != 1
            or ld[ld.index('-o')+1] != str(combined/'candidate.so')):
        raise ValueError('Unexpected fused13 or verify13 toolchain')
    cc[cc.index(include)] = '-I'+str(out)
    ld[ld.index(str(fused/'mmvq.o'))] = str(out/'mmvq.o')
    ld[ld.index('-o')+1] = str(out/'candidate.so')
    return cc, ld


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024*1024), b''):
            h.update(chunk)
    return h.hexdigest()


def verify_base(root, receipt_hash, command_hash):
    receipt = checked(root/'qualification.txt', receipt_hash)
    for line in receipt.splitlines():
        expected, name = line.split()
        if digest(root/name) != expected:
            raise ValueError('Requalify '+name)
    return checked(root/'commands.txt', command_hash)


def probe_header(bench, original, src, fast):
    prefix = once(original[:original.index('template<ggml_type type, class X, bool up>')], 'tokens = 4', 'tokens = 5')
    if ((bench/'fast.cuh').read_text() != fast or (bench/'up.cuh').read_text() != reference(src)
            or (bench/'probe.cu').read_text() != prefix+(HERE/'probe.inc').read_text()):
        raise ValueError('Rebuild and rerun the IQ1_M probe')
    return fast


def build(log):
    if log.resolve() != HERE/'probe.txt':
        raise ValueError('Expected local guarded probe')
    for name in ('build.exit', 'probe.exit'):
        if (HERE/name).read_text().strip() != '0':
            raise ValueError('Check guarded '+name)
    if (HERE/'probe.log').stat().st_size:
        raise ValueError('Check probe errors')
    selected = qualified(score(log.read_text()))
    repo = HERE.parents[1]/'llama.cpp'
    if subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip() != PIN:
        raise ValueError('Requalify upstream')
    fused = verify_base(FUSED, '02d1198384c8cc211e2b5c2ce77796d54e999e0e31ce0627096143259509c757',
                        'f6a557441f6e6269abf37177846d8836d6c40704fbb2742244909ecbcec2a00b')
    combined = verify_base(COMBINED, '7d255f829c9159835b8d03373322e37c8e81ab1b06a231564a3be237b7db0f95',
                           'eb065f00896abf6aac3459d6ba6229b868b10f08a853c3cbb061728f55f6b012')
    src = checked(FIVE/'mmvq.cu','cc96990979cb68fb9471162b0ccbc8a189647bdca27666e77e9335ebc5a0389c')
    original = checked(T7/'probe.cu','5d9858e6ce1e67c62aecb7cb6273bc0b439ad32eaacad0a8594d665e8287317b')
    fast = probe_header(HERE/'bench', original, src, program(repo/'ggml/src'))
    out = HERE/'full'
    cmds = commands(fused, combined, FUSED, COMBINED, out)
    source = dispatch((FUSED/'mmvq.cu').read_text(), selected)
    print('Qualified', selected, flush=True)
    out.mkdir()
    (out/'packed.cuh').write_text((FUSED/'packed.cuh').read_text()+'\n'+fast)
    (out/'mmvq.cu').write_text(source)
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
