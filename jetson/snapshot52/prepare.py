"""Stage a private isolated trial locally. Never read installed model or project files."""
import hashlib
from pathlib import Path
import shutil
import sys


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def prepare(out):
    out = Path(out).resolve()
    if out == ROOT or ROOT in out.parents:
        raise ValueError('Use a fresh directory outside the checkout')
    out.mkdir(mode=0o700)
    snapshot = ROOT/'snapshots/2026-12-12-boost'
    for source in [HERE/'run', HERE/'manager.py', HERE/'worker.py',
                   ROOT/'quality/snapshot52/client.py', snapshot/'upstream',
                   HERE.parent/'profile.boost', HERE.parent/'boost.sha256',
                   HERE.parent/'tune/monitor.py']:
        shutil.copyfile(source, out/source.name)
    server = 'llama.cpp/build/bin/llama-server'
    pinned, = [line for line in (snapshot/'runtime.sha256').read_text().splitlines()
               if line.endswith('  ./'+server)]
    with (out/'runtime.sha256').open('x') as checks:
        print(pinned, file=checks)
        for name in ('qwen4', 'serve', 'tune/monitor.py', 'profile.boost', 'boost.sha256'):
            print(hashlib.sha256((HERE.parent/name).read_bytes()).hexdigest(), name, sep='  ', file=checks)
    files = sorted(out.iterdir())
    with (out/'inputs.sha256').open('x') as checks:
        for path in files:
            print(hashlib.sha256(path.read_bytes()).hexdigest(), path.name, sep='  ', file=checks)


if __name__ == '__main__':
    prepare(sys.argv[1])
