"""Prepare the isolated, guarded Round 56 client outside the checkout."""
import hashlib
from pathlib import Path
import shutil
import sys

from jetson.switch55 import prepare as launcher


def prepare(out):
    out = Path(out).resolve()
    launcher.prepare(out)
    (out/'client.py').rename(out/'switch55.py')
    for name in ('client.py', 'tasks.py'):
        shutil.copyfile(Path(__file__).with_name(name), out/name)
    with (out/'inputs.sha256').open('w') as sums:
        for path in sorted(out.iterdir()):
            if path.name != 'inputs.sha256':
                print(hashlib.sha256(path.read_bytes()).hexdigest(), path.name, sep='  ', file=sums)


if __name__ == '__main__':
    prepare(sys.argv[1])
