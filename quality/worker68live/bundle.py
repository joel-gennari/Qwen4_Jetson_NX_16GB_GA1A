"""Build a synthetic-only bundle. Runtime, checkout and test data stay separate."""
import hashlib
from pathlib import Path
import shutil
import sys


def build(root, name):
    if name not in ('probe', 'project'):
        raise ValueError('Unknown trial')
    root.mkdir(mode=0o700)
    files = {
        'client.py': 'quality/worker68live/'+name+'.py',
        'run': 'quality/decomp45/run',
        'transport.py': 'quality/review27/client.py',
        'monitor.py': 'jetson/tune/monitor.py',
        'boost.sha256': 'jetson/boost.sha256',
        'chat/request_usage.py': 'chat/request_usage.py',
    }
    modules = ['__init__', 'provider']
    if name == 'project':
        modules = [p.stem for p in Path('ga1a_worker').glob('*.py') if not p.name.startswith('test_')]
    for mod in modules:
        filename = f'ga1a_worker/{mod}.py'
        files[filename] = filename
    for target, source in files.items():
        path = root/target
        path.parent.mkdir(exist_ok=True)
        shutil.copyfile(source, path)
    (root/'inputs.sha256').write_text(''.join(
        f'{hashlib.sha256((root/target).read_bytes()).hexdigest()}  {target}\n' for target in sorted(files)))


if __name__ == '__main__':
    build(Path(sys.argv[1]), sys.argv[2])
