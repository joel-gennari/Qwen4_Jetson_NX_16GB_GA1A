"""Stage only reviewed synthetic inputs and the guarded device runner."""
from pathlib import Path
import shutil
import sys
from jetson.ista144.bundle import build

if __name__ == '__main__':
    out = Path(sys.argv[1])
    build(out)
    here = Path(__file__).resolve().parent
    shutil.copyfile(here.parent/'ista147/screen.py',out/'previous.py')
    shutil.copyfile(here/'screen.py',out/'screen.py')
    (out/'profile').write_text(sys.argv[2])
    shutil.copyfile(here/'timing.py',out/'timing.py')
    if sys.argv[2] in ('timing','timing-one','coding'):
        script = out/'run'
        script.write_text(script.read_text().replace('screen.py','timing.py'))
