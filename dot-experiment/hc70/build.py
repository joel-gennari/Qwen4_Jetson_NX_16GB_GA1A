"""Compile the isolated HC test with the pinned T5 fixture and toolchain."""
import os
from pathlib import Path
import shlex
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from verify12.build import PIN, T5, checked

# stages, cooperative double units, pad, trim, unroll
MODES = ((3,0,0,0,1), (4,0,0,0,1), (3,0,0,1,2),
         (2,1,0,0,1), (2,1,1,0,1), (2,1,1,1,2))


def spec(mode):
    stages, coop, pad, trim, unroll = MODES[mode-1]
    size = stages*64*(272*(1+coop)+16*pad)
    return 'hc70<' + ','.join(map(str, MODES[mode-1])) + '>', size


def fixture():
    orig = checked(HERE.parent/'q814/probe.cu', '5814b1c05e4d5d7a9cae23838f68e060b6adf5a56b28a16cb2a08ccbe5e2238a')
    head = orig[:orig.index('    int before,after;')].replace('"q8.cuh"', '"hc.cuh"').replace(', reduced=34816', '')
    inputs = orig[orig.index('    std::mt19937'):orig.index('    for (int n :')].replace('rng(819214)', 'rng(seed)')
    setup, launch = [], []
    for mode in range(1, len(MODES)+1):
        kernel, size = spec(mode)
        setup.append(f'    CHECK(cudaFuncSetAttribute(({kernel}),cudaFuncAttributeMaxDynamicSharedMemorySize,{size}));')
        launch.append(f'                case {mode}: {kernel}<<<grid,threads,{size},stream>>>(xt,yt,b,n,stride); break;')
    return (head.replace('int main()', 'int test(int seed)')
            + '\n'.join(setup)+'\n'+inputs
            + (HERE/'probe.inc').read_text().replace('// MODES','\n'.join(launch)))


def build():
    repo = HERE.parents[1] / 'llama.cpp'
    if subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip()!=PIN:
        raise ValueError('Requalify upstream first')
    flags = shlex.split(checked(T5/'bench/command','72237084cc3631d921eaa637cdd439def3ee397d9dcfd115379c10b5d334edab'))
    if flags[-3:] != [str(T5/'probe.cu'), '-o', 'probe'] or not any('sm_87' in f for f in flags):
        raise ValueError('Recheck compiler arguments')
    base = checked(T5/'bench/base.cuh', '731cbfa0f8a432f4db709b219e4a16330f668bd1fd15f7db6ac0fd4733954d46')
    out = HERE/'bench'
    out.mkdir()
    (out/'base.cuh').write_text(base)
    (out/'probe.cu').write_text(fixture())
    (out/'hc.cuh').write_bytes((HERE/'hc.cuh').read_bytes())
    env = dict(os.environ, TMPDIR=str(out), CUDA_CACHE_PATH=str(out/'cache'))
    subprocess.run(flags[:-3]+['-Xptxas=-v','probe.cu','-o','probe'], check=True, cwd=out, env=env)
    print('Ready')


if __name__ == '__main__':
    build()
