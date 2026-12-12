"""Add only the winning five-position IQ2_XXS path to the isolated down14 library."""
import hashlib
import os
from pathlib import Path
import shlex
import subprocess
import sys

from build import HERE, prior, checked, kernel, fixture, once
from score import MODES, groups, qualified, score

BASE = HERE.parent/'down14/full'
STRIPE = HERE.parent/'verify13/combined/mmq-few.o'
MODE = (4,8,2,2,0)
ANCHOR = '    const int64_t ids_stride = ids ? ids->nb[1] / ggml_type_size(ids->type) : 0;'
LAUNCH = '''

    if (ids_d && fusion && fusion->gate && fusion_local.gate && src0->type == GGML_TYPE_IQ2_XXS &&
            fusion->gate->type == GGML_TYPE_IQ2_XXS && fusion_local.glu_op == GGML_GLU_OP_SWIGLU &&
            !fusion_local.shared_up && !fusion_local.x_bias && !fusion_local.gate_bias &&
            !fusion_local.x_scale && !fusion_local.gate_scale &&
            ne00 == 2048 && ne01 == 512 && ne02 == 256 && ne03 == 1 &&
            ne10 == 2048 && ne12 == 5 && ne13 == 1 && ne0 == 512 && ne3 == 1 &&
            ncols_dst == 5 && nchannels_dst == 8 && nchannels_y == 1 &&
            ids->ne[0] == 8 && ids->ne[1] == 5 && ids_stride >= 8 && ids_stride <= INT32_MAX/5 &&
            ggml_are_same_shape(src0, fusion->gate) && ggml_is_contiguous(src0) &&
            ggml_is_contiguous(fusion->gate) && s01 == 8 && s02 == 4096 &&
            stride_col_y == 64 && stride_channel_dst == 512 && stride_col_dst == 4096 &&
            (reinterpret_cast<uintptr_t>(src0->data) & 3u) == 0 &&
            (reinterpret_cast<uintptr_t>(fusion_local.gate) & 3u) == 0 &&
            ggml_cuda_info().devices[ctx.device].warp_size == 32) {
        // Two 66-byte blocks occupy 33 aligned words. Every row contains four pairs.
        static_assert(sizeof(block_iq2_xxs) == 66 && QK_K == 256 && QK8_1 == 32);
        // Same device and stream as src1_q8_1. Rebuild the plan on every replay.
        ggml_cuda_pool_alloc<int2> plan(ctx.pool(), 40);
        plan14<<<1, 64, 0, stream>>>(ids_d, int(ids_stride), plan.get());
        CUDA_CHECK(cudaGetLastError());
        grouped15<4, 8, 2, 2, 0><<<dim3(64, 8, 5), dim3(32, 4), 0, stream>>>(
            src0->data, reinterpret_cast<const block_q8_1 *>(src1_q8_1.get()), plan.get(), ids_d,
            int(ids_stride), fusion_local.gate, dst_d, s01, stride_col_y, stride_col_dst, s02, stride_channel_dst);
        CUDA_CHECK(cudaGetLastError());
        return;
    }
'''


def winner(data):
    eligible = qualified(data)
    if MODE not in eligible:
        raise ValueError('Mode 5 missed parity or timing gate')
    for p in (0,1):
        if min(eligible,key=lambda m: groups(data,p,MODES.index(m)+1)[0]) != MODE:
            raise ValueError('Different weighted winner')
    return MODE


def dispatch(src, mode):
    if (mode != MODE or 'grouped15<' in src or 'plan14<<<' in src or
            src.count('reuse_down<GGML_TYPE_IQ2_XS, 4>') != 1 or
            src.count('clustered2048<4, 1, 2>') != 2):
        raise ValueError('Recheck down14 dispatch or winner')
    return once(src,ANCHOR,ANCHOR+LAUNCH)


def commands(text, base, stripe, out):
    cc, ld = map(shlex.split,text.splitlines())
    include = '-I'+str(base)
    if (cc[-4:] != ['-c','mmvq.cu','-o','mmvq.o'] or cc.count(include) != 1
            or not any('sm_87' in s for s in cc) or '-DGGML_CUDA_USE_GRAPHS' not in cc
            or ld.count(str(base/'mmvq.o')) != 1 or ld.count(str(stripe)) != 1
            or ld[ld.index('-o')+1] != str(base/'candidate.so')):
        raise ValueError('Unexpected down14 graph toolchain')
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
    receipt = checked(BASE/'qualification.txt','a16abc6983f86bdb90fc965af671030d054f2deed5172bc28f6247595e99fc6a')
    for line in receipt.splitlines():
        expected,name = line.split()
        if digest(BASE/name) != expected:
            raise ValueError('Requalify '+name)
    if digest(STRIPE) != '47dc31d4689f58b32dd97d0434b69ca407e20fe318dbce1af87ddd6b8d90db87':
        raise ValueError('Requalify verify13')
    return checked(BASE/'commands.txt','c4870775e6665343506250e112092d9981c3ef55e2a2e0bc03cfdadcdc8e8428')


def probe_header(bench,fast,original):
    prefix = original[:original.index('template<ggml_type type, class X, bool up>')]
    prefix = once(once(prefix,'tokens = 4','tokens = 5'),'#include "up.cuh"','')
    header = kernel(fast)
    if ((bench/'fast.cuh').read_text() != fast+'\n'+header or
            (bench/'probe.cu').read_text() != prefix+fixture()):
        raise ValueError('Rebuild and rerun group15')
    return header


def build(log):
    if log.resolve() != HERE/'probe.txt' or (HERE/'probe.log').stat().st_size:
        raise ValueError('Expected guarded local probe')
    if any((HERE/name).read_text().strip() != '0' for name in ('build.exit','probe.exit')):
        raise ValueError('Check guarded exits')
    selected = winner(score(checked(log,'799c65b33769e9c6c4ef560cf39050aaac9ae81c37e4dacffef0399cbc9cd7f2')))
    repo = HERE.parents[1]/'llama.cpp'
    if subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip() != prior['PIN']:
        raise ValueError('Requalify upstream')
    checked(repo/'ggml/src/ggml-cuda/common.cuh','7e5cfb8e8f49c554986ad51ea06a68ff11d0c9aec625d516d516d5817e23a63c')
    out = HERE/'full'
    cmds = commands(verify_base(),BASE,STRIPE,out)
    fast = checked(prior['T13']/'packed.cuh','d09278b5bf39c27ab76b2a7f22fdbe713d6218f949d5a479d2e3131a1ec9e362')
    original = checked(prior['T7']/'probe.cu','5d9858e6ce1e67c62aecb7cb6273bc0b439ad32eaacad0a8594d665e8287317b')
    header = probe_header(HERE/'bench',fast,original)
    src = dispatch((BASE/'mmvq.cu').read_text(),selected)
    print('Qualified',selected,flush=True)
    out.mkdir()
    (out/'packed.cuh').write_text((BASE/'packed.cuh').read_text()+'\n'+header)
    (out/'mmvq.cu').write_text(src)
    (out/'commands.txt').write_text(''.join(shlex.join(cmd)+'\n' for cmd in cmds))
    env = dict(os.environ,TMPDIR=str(out),CUDA_CACHE_PATH=str(out/'cache'))
    for cmd in cmds:
        subprocess.run(cmd,cwd=out,check=True,env=env)
    receipt = ''.join(digest(out/name)+'  '+name+'\n'
                      for name in ('packed.cuh','mmvq.cu','mmvq.o','candidate.so'))
    (out/'qualification.txt').write_text(receipt)
    (out/'libggml-cuda.so.1').symlink_to('candidate.so')
    print(receipt,end='')


if __name__ == '__main__':
    build(Path(sys.argv[1]))
