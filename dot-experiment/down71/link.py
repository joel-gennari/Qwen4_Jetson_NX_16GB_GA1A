"""Build an isolated CUDA backend on top of group15/full. Never install it."""
from hashlib import sha256
import os
from pathlib import Path
import shlex
import subprocess
import sys

from build import BASE, HERE, PACKED, PIN, checked, fixture, prefix
from score import MODES, TYPES, score, select
from verify12.build import once

ANCHOR='    if (ids_d && src0->type == GGML_TYPE_IQ2_XS && ne00 == 512 && ne01 == 2048 && ne02 == 256 &&'
CALL='''
    if (ids_d && (src0->type == GGML_TYPE_IQ2_XS || src0->type == GGML_TYPE_IQ2_S) &&
            ne00 == 512 && ne01 == 2048 && ne02 == 256 && ne03 == 1 &&
            ne10 == 512 && ne12 == 5 && ne13 == 1 && ne0 == 2048 && ne3 == 1 &&
            ncols_dst == 5 && nchannels_dst == 8 && nchannels_y == 8 &&
            ids->ne[0] == 8 && ids->ne[1] == 5 && ids_stride >= 8 && ids_stride <= INT32_MAX/5 &&
            !fusion_local.shared_up && !fusion_local.gate && !fusion_local.x_bias &&
            !fusion_local.gate_bias && !fusion_local.x_scale && !fusion_local.gate_scale &&
            s01 == 2 && s02 == 4096 && stride_channel_y == 16 && stride_col_y == 128 &&
            stride_channel_dst == 2048 && stride_col_dst == 16384 && ggml_is_contiguous(src0) &&
            (reinterpret_cast<uintptr_t>(src0->data) & 3u) == 0 &&
            ggml_cuda_info().devices[ctx.device].cc == 870 &&
            ggml_cuda_info().devices[ctx.device].warp_size == 32) {
        ggml_cuda_pool_alloc<int2> plan(ctx.pool(), 40);
        pair_routes<<<1,64,0,stream>>>(ids_d, int(ids_stride), plan.get());
        CUDA_CHECK(cudaGetLastError());
        if (src0->type == GGML_TYPE_IQ2_XS) {
            down71<GGML_TYPE_IQ2_XS,8,1,0,2><<<dim3(64,40),dim3(32,8),0,stream>>>(
                src0->data, reinterpret_cast<const block_q8_1 *>(src1_q8_1.get()), plan.get(),
                dst_d, s01, stride_col_y, stride_col_dst, s02, stride_channel_y, stride_channel_dst);
        } else {
            down71<GGML_TYPE_IQ2_S,8,1,0,2><<<dim3(64,40),dim3(32,8),0,stream>>>(
                src0->data, reinterpret_cast<const block_q8_1 *>(src1_q8_1.get()), plan.get(),
                dst_d, s01, stride_col_y, stride_col_dst, s02, stride_channel_y, stride_channel_dst);
        }
        CUDA_CHECK(cudaGetLastError());
        return;
    }

'''


def dispatch(source):
    source=once(source,'#include "packed.cuh"','#include "packed.cuh"\n#include "tile.cuh"')
    return once(source,ANCHOR,CALL+ANCHOR)


def qualify(data):
    winner=[select(data,k) for k in TYPES]
    if winner!=[7,0,7] or MODES[6]!=(8,1,0,2):
        raise ValueError('Recheck mode and dispatch')
    for seed in (0,1):
        total=changed=0
        for k,m,layers in zip(TYPES,winner,(24,8,8)):
            medians=data[seed,k,24]
            total+=layers*medians[0]
            changed+=layers*medians[m]
        if changed>.90*total:
            raise ValueError('Insufficient total weighted gain')


def commands(text,out):
    cc,ld=map(shlex.split,text.splitlines())
    inc='-I'+str(BASE)
    if (cc[-4:]!=['-c','mmvq.cu','-o','mmvq.o'] or cc.count(inc)!=1
            or not any('sm_87' in s for s in cc) or '-DGGML_CUDA_USE_GRAPHS' not in cc
            or ld.count(str(BASE/'mmvq.o'))!=1 or ld.count('-o')!=1
            or ld[ld.index('-o')+1]!=str(BASE/'candidate.so')):
        raise ValueError('Unexpected group15 graph toolchain')
    cc[cc.index(inc)]='-I'+str(out)
    ld[ld.index(str(BASE/'mmvq.o'))]=str(out/'mmvq.o')
    ld[ld.index('-o')+1]=str(out/'candidate.so')
    return cc,ld


def link():
    repo=HERE.parents[1]/'llama.cpp'
    if subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip()!=PIN:
        raise ValueError('Requalify upstream')
    checked(HERE/'inputs.sha256','02c0c047b085cf65a27351cdeae9b8d363f3ee5c33dd5ec2715bf91c8402b2b8')
    checked(BASE/'qualification.txt','b92eea1c60f8b5a9f1e295fbc22d3f27cc929626ab648b6ef8fa5338b9aafc18')
    for path,manifest in [(HERE,'inputs.sha256'),(BASE,'qualification.txt')]:
        subprocess.run(['sha256sum','--quiet','-c',manifest],cwd=path,check=True)
    if any((HERE/(name+'.exit')).read_text().strip()!='0' for name in ('build','probe')) or (HERE/'probe.log').stat().st_size:
        raise ValueError('Recheck stage exits')
    qualify(score((HERE/'probe.txt').read_text()))
    bench=HERE/'bench'
    if ((bench/'probe.cu').read_text()!=prefix()+fixture()
            or (bench/'tile.cuh').read_bytes()!=(HERE/'tile.cuh').read_bytes()):
        raise ValueError('Probe source changed')
    checked(bench/'fast.cuh',PACKED)
    if sha256((HERE.parent/'verify13/combined/mmq-few.o').read_bytes()).hexdigest() != (
            '47dc31d4689f58b32dd97d0434b69ca407e20fe318dbce1af87ddd6b8d90db87'):
        raise ValueError('Requalify verification kernel')
    out=HERE/'full'
    cmds=commands(checked(BASE/'commands.txt','f87bc7500b45d0cfba30a604c1f419b0077d690036745963725fda6e00eaa6ca'),out)
    src=dispatch((BASE/'mmvq.cu').read_text())
    out.mkdir()
    (out/'packed.cuh').write_bytes((BASE/'packed.cuh').read_bytes())
    (out/'tile.cuh').write_bytes((bench/'tile.cuh').read_bytes())
    (out/'mmvq.cu').write_text(src)
    (out/'commands.txt').write_text(''.join(shlex.join(cmd)+'\n' for cmd in cmds))
    env=dict(os.environ,TMPDIR=str(out),CUDA_CACHE_PATH=str(out/'cache'))
    for cmd in cmds:
        subprocess.run(cmd,cwd=out,env=env,check=True)
    names=['packed.cuh','tile.cuh','mmvq.cu','mmvq.o','candidate.so']
    receipt=subprocess.check_output(['sha256sum',*names],cwd=out,text=True)
    (out/'qualification.txt').write_text(receipt)
    (out/'libggml-cuda.so.1').symlink_to('candidate.so')
    print(receipt,end='')


if __name__=='__main__':
    link()
