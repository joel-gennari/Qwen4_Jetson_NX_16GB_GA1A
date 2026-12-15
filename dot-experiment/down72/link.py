"""Generate only the qualified Round 72 launch branches in a private backend."""
import importlib.util
from hashlib import sha256
import os
from pathlib import Path
import shlex
import subprocess

from build import BASE, HERE, OLD, PACKED, PIN, TILE, checked, fixture, prefix
from score import MODES, TYPES, reduction, select, score
from verify12.build import once

checked(OLD/'link.py','0869587b1eee71ca6003915e5ad4db888e5763a8dbd33922e9cdf4b635818d67')
spec=importlib.util.spec_from_file_location('down71_link',OLD/'link.py')
prior=importlib.util.module_from_spec(spec)
spec.loader.exec_module(prior)
ANCHOR=prior.ANCHOR


def winners(data):
    if any(reduction(data,s)<.10 for s in (0,1)):
        raise ValueError('Insufficient total mixed gain')
    return {k:select(data,k) for k in TYPES if select(data,k)}


def dispatch(source,selected):
    if not selected or not set(selected)<=set(TYPES):
        raise ValueError('No valid launch')
    source=once(source,'#include "packed.cuh"','#include "packed.cuh"\n#include "tile.cuh"\n#include <cstdio>')
    calls=[]
    for k,m in selected.items():
        if type(m)!=int or not 1<=m<=len(MODES):
            raise ValueError('Bad kernel mode')
        w,stage,local,tiles=MODES[m-1]
        kind='GGML_TYPE_IQ2_'+k.upper()
        guard=prior.CALL[:prior.CALL.index('        if (src0->type')]
        guard=once(guard,'(src0->type == GGML_TYPE_IQ2_XS || src0->type == GGML_TYPE_IQ2_S)',
                   'src0->type == '+kind)
        guard=once(guard,'        ggml_cuda_pool_alloc<int2>',f'''        static thread_local bool first72 = true;
        if (first72) {{
            std::fprintf(stderr,"GA1A_DOWN72 {k} mode={m}\\n");
            first72 = false;
        }}
        ggml_cuda_pool_alloc<int2>''')
        calls.append(guard+f'''        down71<{kind},{w},{stage},{local},{tiles}><<<dim3({1024//(w*tiles)},40),dim3(32,{w}),0,stream>>>(
            src0->data, reinterpret_cast<const block_q8_1 *>(src1_q8_1.get()), plan.get(),
            dst_d, s01, stride_col_y, stride_col_dst, s02, stride_channel_y, stride_channel_dst);
        CUDA_CHECK(cudaGetLastError());
        return;
    }}
''')
    return once(source,ANCHOR,''.join(calls)+ANCHOR)


def link():
    repo=HERE.parents[1]/'llama.cpp'
    if subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip()!=PIN:
        raise ValueError('Requalify upstream')
    checked(HERE/'inputs.sha256','85514faf858ff8f5e9570e4aa990d1c48fbc8c05b6760a5e7c609ddbe44580ab')
    checked(BASE/'qualification.txt','b92eea1c60f8b5a9f1e295fbc22d3f27cc929626ab648b6ef8fa5338b9aafc18')
    for path,manifest in [(HERE,'inputs.sha256'),(BASE,'qualification.txt')]:
        subprocess.run(['sha256sum','--quiet','-c',manifest],cwd=path,check=True)
    if any((HERE/(name+'.exit')).read_text().strip()!='0' for name in ('build','probe')) or (HERE/'probe.log').stat().st_size:
        raise ValueError('Recheck stage exits')
    selected=winners(score((HERE/'probe.txt').read_text()))
    bench=HERE/'bench'
    if (bench/'probe.cu').read_text()!=prefix()+fixture():
        raise ValueError('Probe source changed')
    checked(bench/'tile.cuh',TILE)
    checked(bench/'fast.cuh',PACKED)
    if sha256((HERE.parent/'verify13/combined/mmq-few.o').read_bytes()).hexdigest() != (
            '47dc31d4689f58b32dd97d0434b69ca407e20fe318dbce1af87ddd6b8d90db87'):
        raise ValueError('Requalify verification kernel')
    out=HERE/'full'
    cmds=prior.commands(checked(BASE/'commands.txt','f87bc7500b45d0cfba30a604c1f419b0077d690036745963725fda6e00eaa6ca'),out)
    src=dispatch((BASE/'mmvq.cu').read_text(),selected)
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
