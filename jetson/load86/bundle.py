"""Add the GPU sampler to a fresh Round 73 replay and cover it in the manifest."""
from hashlib import sha256
from pathlib import Path
import shutil
import sys

from jetson.stock73 import bundle


def build(out):
    bundle.build(out)
    shutil.copyfile(Path(__file__).with_name('sample.py'), out/'sample.py')
    session = out/'session'
    original = session.read_text()
    if original.count('"$d/measure.py"') != 1:
        raise ValueError('Unexpected Round 73 session')
    session.write_text(original.replace('"$d/measure.py"', '"$d/sample.py"'))
    manifest = out/'manifest'
    lines = [line for line in manifest.read_text().splitlines()
             if not line.endswith('  '+out.name+'/session')]
    for path in (session, out/'sample.py'):
        lines.append(f'{sha256(path.read_bytes()).hexdigest()}  {out.name}/{path.name}')
    manifest.write_text('\n'.join(lines)+'\n')


if __name__ == '__main__':
    build(Path(sys.argv[1]))
