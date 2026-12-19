"""No grader or expected outputs on the device."""
import json
from pathlib import Path
import shutil
import sys

from jetson.ista144.bank import verified


def build(out):
    out.mkdir(mode=0o700)
    root = Path(__file__).resolve().parent
    for path in (root/'screen.py', root.parent/'ista133/trial.py', root.parent/'ista132/probe.py',
                 root.parent/'ista138/study.py'):
        shutil.copyfile(path,out/path.name)
    (out/'peer.py').write_text('from ga1a_os.ista_session import LIBS\n')
    (out/'jobs.json').write_text(json.dumps(verified()))
    (out/'run').write_text("""set -eu
umask 077
ulimit -c 0
trap 'echo "$?" >exit' EXIT
python3 -IBu screen.py
""")


if __name__=='__main__':
    build(Path(sys.argv[1]))
