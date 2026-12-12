"""Reuse the pinned NVIDIA MMQ source and CUDA flags from T5."""
import os
from pathlib import Path
import shlex
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from verify12.build import PIN, T5, checked


def build():
    repo = HERE.parents[1] / 'llama.cpp'
    if subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=repo, text=True).strip() != PIN:
        raise ValueError('Requalify upstream first')
    flags = shlex.split((T5/'bench/command').read_text())
    if flags[-3:] != [str(T5/'probe.cu'), '-o', 'probe'] or not any('sm_87' in f for f in flags):
        raise ValueError('Recheck compiler arguments')
    base = checked(T5/'bench/base.cuh', '731cbfa0f8a432f4db709b219e4a16330f668bd1fd15f7db6ac0fd4733954d46')
    out = HERE/'bench'
    out.mkdir()
    (out/'base.cuh').write_text(base)
    for name in ('q8.cuh', 'probe.cu'):
        (out/name).write_bytes((HERE/name).read_bytes())
    env = dict(os.environ, TMPDIR=str(out), CUDA_CACHE_PATH=str(out/'cache'))
    subprocess.run(flags[:-3]+['-Xptxas=-v', 'probe.cu', '-o', 'probe'], check=True, cwd=out, env=env)
    print('Ready')


if __name__ == '__main__':
    build()
