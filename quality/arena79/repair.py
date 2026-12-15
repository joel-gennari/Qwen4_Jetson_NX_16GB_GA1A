"""Prepare a second, limited job from the reviewed first run, never from live projects."""
from pathlib import Path
import sys

from quality.adaptive47.prepare import manifest
from .bundle import prepare


def build(root, original):
    prepare(root)
    names = ['level.js', 'rules.js', 'ray.js', 'motion.js', 'keys.js']
    for name in names:
        (root/name).write_bytes((original/name).read_bytes())
    (root/'task.py').rename(root/'initial.py')
    (root/'task.py').write_bytes(Path(__file__).with_name('followup.py').read_bytes())
    manifest(root)


if __name__ == '__main__':
    build(Path(sys.argv[1]), Path(sys.argv[2]))
