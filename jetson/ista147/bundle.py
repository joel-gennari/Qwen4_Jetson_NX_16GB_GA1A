"""Prepare synthetic requests without answers or grading code."""
from pathlib import Path
import shutil
import sys
from jetson.ista144.bundle import build

if __name__ == '__main__':
    out = Path(sys.argv[1])
    build(out)
    shutil.copyfile(Path(__file__).with_name('screen.py'),out/'screen.py')
