"""Prepare the exact workstation launcher, a frozen repair and the private runner."""
import json
from pathlib import Path
import shlex
import shutil
import sys

from ga1a_os import desktop, ista_session
from quality.ista131 import bundle, report


def build(out):
    out.mkdir(mode=0o700)
    ref, solved = report.originals()[0]
    if not solved:
        raise ValueError('Expected a solved control')
    (out/'case.json').write_text(json.dumps([bundle.tasks()[0]['prompt'], ref['answer_sha256']]))
    shutil.copyfile(ista_session.__file__, out/'peer.py')
    shutil.copyfile(Path(__file__).with_name('probe.py'), out/'probe.py')
    shutil.copyfile(Path(__file__).with_name('workstation.py'), out/'workstation.py')
    (out/'desktop.txt').write_text(shlex.split(desktop.peer_command())[-1])
    (out/'run').write_text('''#!/bin/bash
set -eu
umask 077
dir=$(cd "$(dirname "$0")" && pwd)
trap 'echo "$?" > "$dir/exit"' EXIT
cd "$HOME/.local/share/ga1a-os/current"
python3 -EsBu -c 'import sys, runpy; sys.path.append(sys.argv[1]); runpy.run_module("workstation" if sys.argv[2:] == ["workstation"] else "probe", run_name="__main__")' "$dir" "$@"
''')


if __name__ == '__main__':
    build(Path(sys.argv[1]))
