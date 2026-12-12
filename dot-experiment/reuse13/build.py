"""Instrument an isolated copy of five12. No editing of the qualified backend."""
import hashlib
import os
from pathlib import Path
import shlex
import subprocess

HERE = Path(__file__).resolve().parent
BASE = HERE.parent/'five12/five'
PIN = '1f48d0c2dfbd2677bfd728649b71ef49e93afa80'
QUALIFIED = {
    'packed.cuh':'17336c8eabe04dacac3b09c1ece0386a21d46abdc104dcd5787a53b1450e644f',
    'mmvq.cu':'cc96990979cb68fb9471162b0ccbc8a189647bdca27666e77e9335ebc5a0389c',
    'candidate.so':'6a4b2c9807777e4eabbb1130b1b679e8b3d1433bac9b46984a9cfe256c07f826',
}


def patch(source):
    anchor = '    const int64_t ids_stride = ids ? ids->nb[1] / ggml_type_size(ids->type) : 0;'
    if source.count(anchor) != 1:
        raise ValueError('Recheck MMVQ')
    # All quantization types use this interface before the format-specific switch.
    return '#include "observe.cuh"\n'+source.replace(anchor,anchor+'''
    if (ids && ne00 == 512 && ne01 == 2048 && ne02 == 256 &&
            ncols_dst == 5 && nchannels_dst == 8 && nchannels_y == 8) {
        const int group = src0->type == GGML_TYPE_IQ2_XS ? 1 : src0->type == GGML_TYPE_IQ2_S ? 2 :
                          src0->type == GGML_TYPE_IQ2_XXS ? 0 : -1;
        CUDA_CHECK(reuse13_enqueue(ids_d, ids_stride, group, stream));
    }
''')


def commands(text, base, out):
    cc, ld = map(shlex.split, text.splitlines())
    if (cc[-4:] != ['-c','mmvq.cu','-o','mmvq.o'] or not any('sm_87' in f for f in cc)
            or '-DGGML_CUDA_USE_GRAPHS' not in cc or cc.count('-I'+str(base)) != 1
            or ld.count(str(base/'mmvq.o')) != 1 or ld[ld.index('-o')+1] != str(base/'candidate.so')):
        raise ValueError('Recheck graph build')
    cc[cc.index('-I'+str(base))] = '-I'+str(out)
    ld[ld.index(str(base/'mmvq.o'))] = str(out/'mmvq.o')
    ld[ld.index('-o')+1] = str(out/'candidate.so')
    return cc, ld


def digest(path):
    with path.open('rb') as stream:
        h = hashlib.sha256()
        for data in iter(lambda: stream.read(1024*1024), b''):
            h.update(data)
    return h.hexdigest()


def main():
    repo = HERE.parents[1]/'llama.cpp'
    if subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip() != PIN:
        raise ValueError('Unexpected upstream revision')
    for name, expected in QUALIFIED.items():
        if digest(BASE/name) != expected:
            raise ValueError('Requalify five12')
    out = HERE/'instrumented'
    cc, ld = commands((BASE/'commands.txt').read_text(),BASE,out)
    out.mkdir()
    (out/'packed.cuh').write_bytes((BASE/'packed.cuh').read_bytes())
    (out/'observe.cuh').write_bytes((HERE/'observe.cuh').read_bytes())
    (out/'smoke.cu').write_bytes((HERE/'smoke.cu').read_bytes())
    (out/'mmvq.cu').write_text(patch((BASE/'mmvq.cu').read_text()))
    env = dict(os.environ,TMPDIR=str(out),CUDA_CACHE_PATH=str(out/'cache'))
    for cmd in ([cc[0],'-std=c++17','-arch=sm_87','smoke.cu','-o','smoke'],cc,ld):
        subprocess.run(cmd,cwd=out,env=env,check=True)
    names = ('smoke.cu','smoke','observe.cuh','mmvq.cu','packed.cuh','mmvq.o','candidate.so')
    receipt = ''.join(digest(out/f)+'  '+f+'\n' for f in names)
    (out/'qualification.txt').write_text(receipt)
    (out/'libggml-cuda.so.1').symlink_to('candidate.so')
    print(receipt,end='')


if __name__ == '__main__':
    main()
