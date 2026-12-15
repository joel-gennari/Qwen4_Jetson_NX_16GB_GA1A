"""Run the same fixed graph fixture with a new tile schedule and seeds."""
import importlib.util
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from score import MODES

OLD=HERE.parent/'down71'
spec=importlib.util.spec_from_file_location('down71_build',OLD/'build.py')
prior=importlib.util.module_from_spec(spec)
spec.loader.exec_module(prior)
PIN,BASE,PACKED,checked=prior.PIN,prior.BASE,prior.PACKED,prior.checked
checked(OLD/'build.py','4dacfd48a88331457f779af1766872eac9bd0627ac477e22a3b3b81efc129cab')
checked(OLD/'capture.inc','e93f9c42a8cb7f8bfe198ad9b2ca135caa34eb223101e5d9f32127f718aef9b2')
TILE='bc2e3859d4eeed2a5954d457b17312dd0927d928d571d86eeaf27bb62132ab54'
checked(OLD/'tile.cuh',TILE)
prior.MODES=MODES
prefix=prior.prefix
original=prior.fixture


def fixture():
    return original().replace('71097 : 71023','72149 : 72101')


if __name__=='__main__':
    for name in ('tile.cuh','capture.inc'):
        with (HERE/name).open('xb') as f:
            f.write((OLD/name).read_bytes())
    prior.HERE=HERE
    prior.fixture=fixture
    prior.build()
