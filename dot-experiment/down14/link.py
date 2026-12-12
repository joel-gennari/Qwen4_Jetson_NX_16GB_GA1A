"""Link only qualified five-position IQ2_XS pairing into the private iq13 candidate."""
import hashlib
import os
from pathlib import Path
import shlex
import subprocess
import sys

from build import FIVE, HERE, PIN, T7, checked, dot, source
from score import qualified, score

BASE = HERE.parent/'iq13/full'
STRIPE = HERE.parent/'verify13/combined/mmq-few.o'
ANCHOR = '    const int64_t ids_stride = ids ? ids->nb[1] / ggml_type_size(ids->type) : 0;'
LAUNCH = '''

    if (ids_d && src0->type == GGML_TYPE_IQ2_XS && ne00 == 512 && ne01 == 2048 && ne02 == 256 &&
            ne03 == 1 && ne10 == 512 && ne12 == 5 && ne13 == 1 && ne0 == 2048 && ne3 == 1 &&
            ncols_dst == 5 && nchannels_dst == 8 && nchannels_y == 8 && ids_stride >= 8 &&
            ids_stride <= INT32_MAX/5 && !fusion_local.shared_up && !fusion_local.gate &&
            !fusion_local.x_bias && !fusion_local.gate_bias && !fusion_local.x_scale && !fusion_local.gate_scale &&
            ggml_cuda_info().devices[ctx.device].warp_size == 32) {
        // Match the quantization buffer's device and stream. Capture both kernels
        // in order and release this allocation first, as required by the VMM pool.
        ggml_cuda_pool_alloc<int2> plan(ctx.pool(), 40);
        pair_routes<<<1, 64, 0, stream>>>(ids_d, int(ids_stride), plan.get());
        CUDA_CHECK(cudaGetLastError());
        reuse_down<GGML_TYPE_IQ2_XS, 4><<<dim3(256, 40), dim3(32, 4), 0, stream>>>(
            src0->data, reinterpret_cast<const block_q8_1 *>(src1_q8_1.get()), ids_d, plan.get(),
            dst_d, s01, stride_col_y, stride_col_dst, s02, stride_channel_y, stride_channel_dst, ids_stride);
        CUDA_CHECK(cudaGetLastError());
        return;
    }
'''


def dispatch(src, selected):
    if selected != {'xs':2,'s':0}:
        raise ValueError('Require IQ2_XS mode 2 only')
    if src.count(ANCHOR) != 1 or 'pair_routes<<<' in src:
        raise ValueError('Unexpected MMVQ source')
    return src.replace(ANCHOR,ANCHOR+LAUNCH)


def commands(text, base, stripe, out):
    cc, ld = map(shlex.split,text.splitlines())
    include = '-I'+str(base)
    if (cc[-4:] != ['-c','mmvq.cu','-o','mmvq.o'] or cc.count(include) != 1
            or not any('sm_87' in s for s in cc) or '-DGGML_CUDA_USE_GRAPHS' not in cc
            or ld.count(str(base/'mmvq.o')) != 1 or ld.count(str(stripe)) != 1
            or ld[ld.index('-o')+1] != str(base/'candidate.so')):
        raise ValueError('Unexpected iq13 graph toolchain')
    cc[cc.index(include)] = '-I'+str(out)
    ld[ld.index(str(base/'mmvq.o'))] = str(out/'mmvq.o')
    ld[ld.index('-o')+1] = str(out/'candidate.so')
    return cc,ld


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024*1024), b''):
            h.update(chunk)
    return h.hexdigest()


def verify_base():
    receipt = checked(BASE/'qualification.txt','6e59f1bb7ad0080bb25076e8cd3d4453da3925f217e57e7151a670fed250e882')
    for line in receipt.splitlines():
        expected,name = line.split()
        if digest(BASE/name) != expected:
            raise ValueError('Requalify '+name)
    if digest(STRIPE) != '47dc31d4689f58b32dd97d0434b69ca407e20fe318dbce1af87ddd6b8d90db87':
        raise ValueError('Requalify verify13')
    return checked(BASE/'commands.txt','7693ee78ed41933b2aaeb7a570ee81af7ddfd4db6e47b494df20a5420817f97d')


def probe_header(bench,fast,original):
    if ((bench/'fast.cuh').read_text() != fast or (bench/'probe.cu').read_text() != source(fast,original)):
        raise ValueError('Rebuild and rerun the down14 probe')
    return dot(fast,'iq2_xs')+dot(fast,'iq2_s')+(HERE/'pair.cuh').read_text()


def build(log):
    if log.resolve() != HERE/'probe.txt' or (HERE/'probe.log').stat().st_size:
        raise ValueError('Expected clean local guarded probe')
    if any((HERE/name).read_text().strip() != '0' for name in ('build.exit','probe.exit')):
        raise ValueError('Check guarded probe exits')
    selected = qualified(score(log.read_text()))
    repo = HERE.parents[1]/'llama.cpp'
    if subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip() != PIN:
        raise ValueError('Requalify upstream')
    checked(repo/'ggml/src/ggml-cuda/common.cuh','7e5cfb8e8f49c554986ad51ea06a68ff11d0c9aec625d516d516d5817e23a63c')
    out = HERE/'full'
    cmds = commands(verify_base(),BASE,STRIPE,out)
    fast = checked(FIVE/'packed.cuh','17336c8eabe04dacac3b09c1ece0386a21d46abdc104dcd5787a53b1450e644f')
    original = checked(T7/'probe.cu','5d9858e6ce1e67c62aecb7cb6273bc0b439ad32eaacad0a8594d665e8287317b')
    header = probe_header(HERE/'bench',fast,original)
    src = dispatch((BASE/'mmvq.cu').read_text(),selected)
    print('Qualified',selected,flush=True)
    out.mkdir()
    (out/'packed.cuh').write_text((BASE/'packed.cuh').read_text()+'\n'+header)
    (out/'mmvq.cu').write_text(src)
    (out/'commands.txt').write_text(''.join(shlex.join(cmd)+'\n' for cmd in cmds))
    env = dict(os.environ, TMPDIR=str(out), CUDA_CACHE_PATH=str(out/'cache'))
    for cmd in cmds:
        subprocess.run(cmd,cwd=out,check=True,env=env)
    receipt = ''.join(digest(out/name)+'  '+name+'\n'
                      for name in ('packed.cuh','mmvq.cu','mmvq.o','candidate.so'))
    (out/'qualification.txt').write_text(receipt)
    (out/'libggml-cuda.so.1').symlink_to('candidate.so')
    print(receipt,end='')


if __name__ == '__main__':
    build(Path(sys.argv[1]))
