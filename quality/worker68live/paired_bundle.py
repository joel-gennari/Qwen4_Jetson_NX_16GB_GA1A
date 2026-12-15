from pathlib import Path
import hashlib
import shutil
import sys
from .bundle import build

if __name__ == '__main__':
    root = Path(sys.argv[1])
    build(root, 'project')
    (root/'client.py').rename(root/'project.py')
    shutil.copyfile(Path(__file__).with_name('pairs.py'), root/'client.py')
    manifest = root/'inputs.sha256'
    manifest.write_text(''.join(f'{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.relative_to(root)}\n'
                                for path in sorted(root.rglob('*')) if path.is_file() and path != manifest))
