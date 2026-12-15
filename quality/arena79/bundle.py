"""Prepare a fresh, owner-only live bundle outside the checkout."""
from pathlib import Path
import shutil
import sys

from quality.worker68live.bundle import build
from quality.adaptive47.prepare import manifest


def prepare(root):
    if Path.cwd().resolve() in root.resolve().parents:
        raise ValueError('Choose a private directory outside the checkout')
    build(root, 'project')
    for file in ('client.py', 'task.py'):
        shutil.copyfile(Path(__file__).with_name(file), root/file)
    launcher = root/'run'
    launcher.write_text(launcher.read_text().replace('boost.sha256','boost72.sha256')
                        .replace('profile.boost','profile.boost72'))
    (root/'boost.sha256').unlink()
    shutil.copyfile('jetson/boost72.sha256', root/'boost72.sha256')
    manifest(root)


if __name__ == '__main__':
    prepare(Path(sys.argv[1]))
