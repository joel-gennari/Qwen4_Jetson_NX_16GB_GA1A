"""Reuse the frozen Round 144 prompts and isolated transport."""
from pathlib import Path
import shutil
import sys

from jetson.ista144 import bundle


def build(out, profile):
    from jetson.ista146.screen import orders
    orders(profile)
    bundle.build(out)
    (out/'profile').write_text(profile)
    shutil.copyfile(Path(__file__).with_name('screen.py'), out/'screen.py')


if __name__ == '__main__':
    build(Path(sys.argv[1]), sys.argv[2])
