"""Repeat the held-out development jobs against the qualified 32K build."""
from hashlib import sha256
from pathlib import Path
import sys

from quality.projects69.bundle import package


def build(root):
    package(root)
    launcher = root/'run'
    text = launcher.read_text()
    if text.count('boost.sha256') != 4 or text.count('profile.boost') != 1:
        raise ValueError('Review the guarded launcher before changing the selected manifest')
    launcher.write_text(text.replace('boost.sha256','boost72.sha256').replace('profile.boost','profile.boost72'))
    (root/'boost.sha256').unlink()
    (root/'boost72.sha256').write_bytes(Path('jetson/boost72.sha256').read_bytes())
    files = sorted(p for p in root.rglob('*') if p.is_file() and p.name != 'inputs.sha256')
    (root/'inputs.sha256').write_text(''.join(
        f'{sha256(p.read_bytes()).hexdigest()}  {p.relative_to(root)}\n' for p in files))


if __name__ == '__main__':
    build(Path(sys.argv[1]))
