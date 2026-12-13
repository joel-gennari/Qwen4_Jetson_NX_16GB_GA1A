"""Bundle for the two additional controls."""
import hashlib
from pathlib import Path
import shutil
import sys

from .prepare import prepare


def extend(work):
    prepare(work)
    schedule = work/'workflow.py'
    manifest = work/'inputs.sha256'
    old = hashlib.sha256(schedule.read_bytes()).hexdigest()
    shutil.copyfile(Path(__file__).with_name('extra.py'), schedule)
    new = hashlib.sha256(schedule.read_bytes()).hexdigest()
    manifest.write_text(manifest.read_text().replace(old+'  workflow.py', new+'  workflow.py'))


if __name__ == '__main__':
    extend(Path(sys.argv[1]))
