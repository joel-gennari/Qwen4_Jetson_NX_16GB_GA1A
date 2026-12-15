"""Package only the worker, transport, guarded launcher and synthetic trial."""
import hashlib
from pathlib import Path
import shutil
import sys

from quality.worker68live.bundle import build


def package(root):
    build(root, 'project')
    (root/'client.py').rename(root/'project.py')
    shutil.copyfile(Path(__file__).with_name('client.py'), root/'client.py')
    manifest = root/'inputs.sha256'
    manifest.write_text(''.join(f'{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.relative_to(root)}\n'
                                for path in sorted(root.rglob('*')) if path.is_file() and path != manifest))


if __name__ == '__main__':
    package(Path(sys.argv[1]))
