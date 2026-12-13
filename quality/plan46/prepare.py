"""Stage the live Qwen client with public prompts only."""
import hashlib
from pathlib import Path
import shutil
import sys

from quality.decomp45.extra import STATE
from quality.decomp45.prepare import build, inputs
from .tasks import TASKS


def jobs():
    return [dict(id=k, problem=v, external=STATE) for k, v in inputs(TASKS).items()]


def prepare(work):
    build(work, jobs())
    (work/'workflow.py').rename(work/'base.py')
    shutil.copyfile(Path(__file__).with_name('schedule.py'), work/'workflow.py')
    (work/'inputs.sha256').write_text(''.join(
        f'{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n'
        for p in sorted(work.iterdir()) if p.name != 'inputs.sha256'))


if __name__ == '__main__':
    prepare(Path(sys.argv[1]))
