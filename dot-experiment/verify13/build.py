"""Isolate the previously measured large Q4_K shape with new synthetic data."""
import os
from pathlib import Path
import shlex
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from verify12.build import PIN, T5, checked, once


def fixture():
    source = checked(T5/'probe.cu', 'b9331a87a43914a3e7f86fd3e4a42446a6d423b4bce45efae80730f30df94d0c')
    prefix = source[:source.index('    for(int rows :')]
    prefix = once(prefix, 'rng(12443)', 'rng(121313)')
    prefix = once(prefix, '#include "single.cuh"', '#include "single.cuh"\n#include "stripe.cuh"')
    return prefix + (HERE/'large.inc').read_text()


def build():
    repo = HERE.parents[1] / 'llama.cpp'
    if subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=repo, text=True).strip() != PIN:
        raise ValueError('Requalify upstream first')
    flags = shlex.split((T5/'bench/command').read_text())
    if flags[-3:] != [str(T5/'probe.cu'), '-o', 'probe'] or not any('sm_87' in f for f in flags):
        raise ValueError('Recheck compiler arguments')
    out = HERE/'bench'
    out.mkdir()
    for name, sha in [
        ('base.cuh', '731cbfa0f8a432f4db709b219e4a16330f668bd1fd15f7db6ac0fd4733954d46'),
        ('single.cuh', 'a67df6698928ab0b2425ec83cea047c10c80f9403d55ed074ee918c38dcc2874'),
        ('stripe.cuh', 'ba3af88962a8cb86c359a7dbaaaf38687ed84520e0049c3539d73d8b54174d36'),
    ]:
        (out/name).write_text(checked(HERE.parent/'verify12/bench'/name, sha))
    (out/'probe.cu').write_text(fixture())
    env = dict(os.environ, TMPDIR=str(out), CUDA_CACHE_PATH=str(out/'cache'))
    subprocess.run(flags[:-3]+['probe.cu', '-o', 'probe'], check=True, cwd=out, env=env)
    print('Ready')


if __name__ == '__main__':
    build()
