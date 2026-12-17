"""Second IQ4_XS replay. Keep the same number of candidates and timing rounds."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from ista117 import bundle as previous

# Warps, resident blocks, neighbouring rows per warp, stage Q8_1 inputs.
MODES = ((4, 4, 2, 0), (8, 2, 2, 0), (4, 3, 2, 1), (8, 2, 2, 1),
         (8, 1, 4, 0), (4, 2, 4, 1), (8, 1, 4, 1), (8, 2, 4, 1))


def bundle(out):
    if len(previous.MODES) != len(MODES):
        raise ValueError('Check the timing schedule')
    previous.prior.bundle(out)
    (out/'fixture.inc').write_text(previous.fixture(MODES,118))
    (out/'tile.cuh').write_bytes((HERE/'dense118.cuh').read_bytes())
    files = [p.name for p in out.iterdir() if p.name != 'inputs.sha256']
    (out/'inputs.sha256').write_text(previous.prior.manifest(out, files))


if __name__ == '__main__':
    bundle(Path(sys.argv[1]))
