"""Link one qualified fused gate path into a private copy of the previous winner."""
from pathlib import Path
import os
import shutil
import shlex
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = HERE/'full'
BASE = ROOT/'ista99/full'
PROBE = ROOT/'ista100'
HEADERS = ('packed.cuh','tile.cuh','iq3.cuh')
RECEIPT = '437b3ff2d140f3d3a7cdca0466ec405ac47b4d3d1969ce97e0b6e94c44d6fa34'
COMMANDS = '3e02572ac736d762d57eb6383332bd4c10d1d8b0735d6268395834c5fcd5c361'
TIMINGS = 'e6c8a47c5fa1d30282b6e2f09653a9bff36cec530ca5ad95ed6d25cd52cefa5a'
TILE = '742ae30a476e60e11729dc26a16e5359dcd4cc6aef5c4c84883af0a8444986d8'
GATE = '4e9657d1216637e5b10386c8aaf5a3c9bce7326c8e0c60a9a8279623b9282249'
NAME = 'gate100'
KIND = 'IQ2_XS'
MODE = 5
SPEC = (4,6,2,1,0,4)


def dispatch(source):
    # Share the production five-position gate's complete shape and stride checks.
    anchor = '    if (ids_d && fusion && fusion->gate && fusion_local.gate && src0->type == GGML_TYPE_IQ2_XXS &&'
    include = '#include "iq3.cuh"'
    if source.count(anchor) != 1 or source.count(include) != 1 or NAME in source:
        raise ValueError('Unexpected CUDA source')
    start = source.index(anchor)
    end = source.index('        // Two 66-byte blocks', start)
    guard = source[start:end]
    warp = 'ggml_cuda_info().devices[ctx.device].warp_size == 32'
    if guard.count('GGML_TYPE_IQ2_XXS') != 2 or guard.count(warp) != 1:
        raise ValueError('Unexpected fusion guard')
    guard = guard.replace('GGML_TYPE_IQ2_XXS', 'GGML_TYPE_'+KIND)
    guard = guard.replace(warp, 'ggml_cuda_info().devices[ctx.device].cc == 870 && '+warp)
    spec = ','.join(map(str,SPEC))
    warps, tiles = SPEC[0], SPEC[-1]
    call = f'''        static thread_local bool first = true;
        if (first) {{
            std::fprintf(stderr, "ISTA_GATE {KIND} mode={MODE}\\n");
            first = false;
        }}
        ggml_cuda_pool_alloc<int2> plan(ctx.pool(), 40);
        plan14<<<1,64,0,stream>>>(ids_d, int(ids_stride), plan.get());
        CUDA_CHECK(cudaGetLastError());
        {NAME}<{spec}><<<dim3({256//(warps*tiles)},40),dim3(32,{warps}),0,stream>>>(
            src0->data, fusion_local.gate, reinterpret_cast<const block_q8_1 *>(src1_q8_1.get()),
            plan.get(), dst_d, stride_col_y);
        CUDA_CHECK(cudaGetLastError());
        return;
    }}

'''
    return (source[:start]+guard+call+source[start:]).replace(include, include+f'\n#include "{NAME}.cuh"')


def link():
    from original import checked, commands
    if subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT/'llama.cpp',text=True).strip() != '1f48d0c2dfbd2677bfd728649b71ef49e93afa80':
        raise ValueError('Requalify upstream')
    checked(PROBE/'probe/probe.txt',TIMINGS)
    if (PROBE/'probe/exit').read_text().strip() != '0' or (PROBE/'probe/probe.log').stat().st_size:
        raise ValueError('Unqualified replay')
    header = checked(HERE/(NAME+'.cuh'),GATE)
    tile = checked(PROBE/'bench/tile.cuh',TILE)
    if not tile.endswith(header):
        raise ValueError('Mismatched gate kernel')
    checked(BASE/'qualification.txt',RECEIPT)
    subprocess.run(['sha256sum','--quiet','-c','qualification.txt'],cwd=BASE,check=True)
    cmds = commands(checked(BASE/'commands.txt',COMMANDS),BASE,OUT)
    OUT.mkdir()
    for name in HEADERS:
        shutil.copyfile(BASE/name,OUT/name)
    (OUT/(NAME+'.cuh')).write_text(header)
    (OUT/'mmvq.cu').write_text(dispatch((BASE/'mmvq.cu').read_text()))
    (OUT/'commands.txt').write_text(''.join(shlex.join(cmd)+'\n' for cmd in cmds))
    for cmd in cmds:
        subprocess.run(cmd,cwd=OUT,env=dict(os.environ,TMPDIR=str(OUT),CUDA_CACHE_PATH=str(OUT/'cache')),check=True)
    files = [*HEADERS,NAME+'.cuh','mmvq.cu','mmvq.o','candidate.so']
    receipt = subprocess.check_output(['sha256sum',*files],cwd=OUT,text=True)
    (OUT/'qualification.txt').write_text(receipt)
    (OUT/'libggml-cuda.so.1').symlink_to('candidate.so')


if __name__ == '__main__':
    link()
