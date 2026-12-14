"""Stage the isolated Round 52 launcher with a Round 55 client."""
import hashlib
from pathlib import Path
import shutil
import sys

from jetson.snapshot52 import prepare as launcher


def prepare(out):
    out = Path(out).resolve()
    launcher.prepare(out)
    (out/'client.py').rename(out/'slot52.py')
    (out/'worker.py').rename(out/'worker52.py')
    for path in ('jetson/switch55/worker.py', 'chat/history55.py', 'quality/switch55/client.py'):
        shutil.copyfile(launcher.ROOT/path, out/Path(path).name)
    files = sorted(out.iterdir())
    with (out/'inputs.sha256').open('w') as sums:
        for path in files:
            if path.name != 'inputs.sha256':
                print(hashlib.sha256(path.read_bytes()).hexdigest(), path.name, sep='  ', file=sums)


if __name__ == '__main__':
    prepare(sys.argv[1])
