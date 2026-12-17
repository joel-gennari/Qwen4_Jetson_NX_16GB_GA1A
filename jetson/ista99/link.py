"""Build a private down72 sibling with one additional, measured IQ3_S branch."""
import hashlib
import os
from pathlib import Path
import shlex
import shutil
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BASE = ROOT/'dot-experiment/down72/full'
PROBE = ROOT/'ista98b'
OUT = HERE/'full'


def checked(path, sha):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != sha:
        raise ValueError('Requalify '+path.name)
    return data.decode()


def dispatch(source):
    # Copy the existing shape, stride, fusion and architecture guards verbatim.
    start = source.index('    if (ids_d && src0->type == GGML_TYPE_IQ2_XS &&\n')
    stop = source.index('    if (ids_d && src0->type == GGML_TYPE_IQ2_XXS &&\n', start)
    block = source[start:stop]
    if block.count('GGML_TYPE_IQ2_XS') != 2 or block.count('down71<GGML_TYPE_IQ2_XS,4,1,0,8>') != 1:
        raise ValueError('Changed original dispatch')
    new = (block.replace('down71<GGML_TYPE_IQ2_XS,4,1,0,8>', 'down98<GGML_TYPE_IQ3_S,4,1,1,8>')
           .replace('GGML_TYPE_IQ2_XS', 'GGML_TYPE_IQ3_S').replace('first72', 'first98')
           .replace('GA1A_DOWN72 xs mode=4', 'ISTA_DOWN98 iq3s mode=7'))
    text = source[:start]+new+source[start:]
    return text.replace('#include "tile.cuh"', '#include "tile.cuh"\n#include "iq3.cuh"')


def commands(raw, base, out):
    cc, ld = map(shlex.split, raw.splitlines())
    if (cc[-4:] != ['-c','mmvq.cu','-o','mmvq.o'] or cc.count('-I'+str(base)) != 1
            or not any('sm_87' in arg for arg in cc) or ld.count(str(base/'mmvq.o')) != 1
            or ld.count('-o') != 1 or ld[ld.index('-o')+1] != str(base/'candidate.so')):
        raise ValueError('Unexpected compiler or link command')
    cc[cc.index('-I'+str(base))] = '-I'+str(out)
    ld[ld.index(str(base/'mmvq.o'))] = str(out/'mmvq.o')
    ld[ld.index('-o')+1] = str(out/'candidate.so')
    return cc, ld


def link():
    if subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT/'llama.cpp',text=True).strip() != '1f48d0c2dfbd2677bfd728649b71ef49e93afa80':
        raise ValueError('Requalify upstream')
    checked(PROBE/'probe/probe.txt','31207ca524a05b2449bf222c100d4379d833797f922839a5c7a361ff197d9d38')
    if (PROBE/'probe/exit').read_text().strip() != '0' or (PROBE/'probe/probe.log').stat().st_size:
        raise ValueError('Unqualified probe')
    tile = checked(PROBE/'bench/tile.cuh','1310d9fe9e24fad639333b6314cef5fee4678a7da1f8aa89049b6544fcf91f46')
    checked(BASE/'qualification.txt','18fb6fa95eb7244c849b888a5c12e4ac2758530ce6a0ec23a8ad1c9e4c4f4941')
    subprocess.run(['sha256sum','--quiet','-c','qualification.txt'],cwd=BASE,check=True)
    cmds = commands(checked(BASE/'commands.txt','abb5b1f3668ead26bfdcacd3c1c45537b95155c3384310d9fb18b06effb76992'),BASE,OUT)
    OUT.mkdir()
    for name in ('packed.cuh','tile.cuh'):
        shutil.copyfile(BASE/name, OUT/name)
    (OUT/'iq3.cuh').write_text(tile)
    (OUT/'mmvq.cu').write_text(dispatch((BASE/'mmvq.cu').read_text()))
    (OUT/'commands.txt').write_text(''.join(shlex.join(cmd)+'\n' for cmd in cmds))
    for cmd in cmds:
        subprocess.run(cmd, cwd=OUT, env=dict(os.environ,TMPDIR=str(OUT),CUDA_CACHE_PATH=str(OUT/'cache')),check=True)
    files = ['packed.cuh','tile.cuh','iq3.cuh','mmvq.cu','mmvq.o','candidate.so']
    receipt = subprocess.check_output(['sha256sum',*files],cwd=OUT,text=True)
    (OUT/'qualification.txt').write_text(receipt)
    (OUT/'libggml-cuda.so.1').symlink_to('candidate.so')


if __name__ == '__main__':
    link()
