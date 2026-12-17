"""Rebuild only mmvq with the bit-tested grouped84 specialization."""
from pathlib import Path
import os
import shlex
import shutil
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BASE = ROOT/'ista124/full'
OUT = HERE/'full'
COMMANDS = '1e751bcb1732b2e8e1ad266136e4d9121cda0b5b5c4ee96fe62ea7811731a728'
RECEIPT = '671efc5b200ad14bbd215297622a08ba43a08de867ade67fada346a12f4de751'
PROBE = 'bbfc4cc109b4051b29d55abebaa6d6101a98f124e7dd2b6b13e20cbac411b3cc'
SCORE = '898ab6d324d36aa10ea45aa2202c6302127a82c713fda510934fa541ca138853'
PACKED = '9c26f8b7a1bb6828e13e445ba8fa23295bbdc3f223bec602300063f22eba57be'
CONTROL = '        grouped15<4, 8, 2, 2, 0><<<dim3(64, 8, 5), dim3(32, 4), 0, stream>>>('
CANDIDATE = r'''        static thread_local bool first84 = true;
        if (first84) {
            std::fprintf(stderr,"GA1A_GROUP84 rows=4\n");
            first84 = false;
        }
        grouped84<4, 8, 2, 2, 0><<<dim3(32, 8, 5), dim3(32, 4), 0, stream>>>('''


def dispatch(src):
    if src.count(CONTROL)!=1 or 'grouped84' in src:
        raise ValueError('Recheck dispatch')
    return src.replace(CONTROL,CANDIDATE)


def link():
    from original import checked, commands
    if subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT/'llama.cpp',text=True).strip() != '1f48d0c2dfbd2677bfd728649b71ef49e93afa80':
        raise ValueError('Requalify upstream')
    checked(BASE/'qualification.txt', RECEIPT)
    subprocess.run(['sha256sum','--quiet','-c','qualification.txt'],cwd=BASE,check=True)
    cmds = commands(checked(BASE/'commands.txt',COMMANDS),BASE,OUT)
    group, = (ROOT/'dot-experiment').glob('group84_*/full/packed.cuh')
    results = group.parents[1]/'results'
    checked(results/'probe.txt',PROBE)
    checked(results/'score.json',SCORE)
    header = checked(group,PACKED)
    if not header.startswith((BASE/'packed.cuh').read_text()+'\n') or header.count('void grouped84(')!=1:
        raise ValueError('Control header changed')
    headers = [line.split()[1] for line in (BASE/'qualification.txt').read_text().splitlines()
               if line.endswith('.cuh')]
    OUT.mkdir()
    for name in headers:
        if name!='packed.cuh':
            shutil.copyfile(BASE/name,OUT/name)
    (OUT/'packed.cuh').write_text(header)
    (OUT/'mmvq.cu').write_text(dispatch((BASE/'mmvq.cu').read_text()))
    (OUT/'commands.txt').write_text(''.join(shlex.join(cmd)+'\n' for cmd in cmds))
    for cmd in cmds:
        subprocess.run(cmd,cwd=OUT,env=dict(os.environ,TMPDIR=str(OUT),CUDA_CACHE_PATH=str(OUT/'cache')),check=True)
    files = headers+['mmvq.cu','mmvq.o','candidate.so']
    receipt = subprocess.check_output(['sha256sum',*files],cwd=OUT,text=True)
    (OUT/'qualification.txt').write_text(receipt)
    (OUT/'libggml-cuda.so.1').symlink_to('candidate.so')


if __name__=='__main__':
    link()
