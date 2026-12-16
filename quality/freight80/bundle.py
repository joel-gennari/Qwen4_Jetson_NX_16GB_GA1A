"""Prepare an owner-only device guard for a paired local host. No project files."""
from pathlib import Path
import shutil
import sys

from quality.adaptive47.prepare import manifest


def build(root):
    if Path(__file__).resolve().parents[2] in root.resolve().parents:
        raise ValueError('Use a fresh private directory outside the repository')
    root.mkdir(mode=0o700)
    for name,source in {'client.py':Path(__file__).with_name('gate.py'),
                        'transport.py':'quality/review27/client.py',
                        'monitor.py':'jetson/tune/monitor.py',
                        'boost72.sha256':'jetson/boost72.sha256'}.items():
        shutil.copyfile(source,root/name)
    original=Path('quality/decomp45/run').read_text()
    if original.count('boost.sha256')!=4 or original.count('profile.boost')!=1:
        raise ValueError('Review the original guard')
    (root/'run').write_text(original.replace('boost.sha256','boost72.sha256')
                           .replace('profile.boost','profile.boost72'))
    manifest(root)


if __name__=='__main__':
    build(Path(sys.argv[1]))
