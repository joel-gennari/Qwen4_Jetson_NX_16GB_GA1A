"""Export only frozen synthetic requests, the client and the guarded runner."""
from pathlib import Path
import json
import shlex
import shutil
import sys

from ga1a_os import desktop, ista_session
from jetson.ista132 import probe, workstation
from jetson.prefix87 import trial as compiler
from quality.ista131.bundle import tasks
from jetson.ista133.traces import cases
from jetson.ista133.projects import fixtures


def build(out):
    out.mkdir(mode=0o700)
    for source, target in [(ista_session.__file__, 'peer.py'), (probe.__file__, 'probe.py'),
                           (Path(__file__).with_name('trial.py'), 'trial.py')]:
        shutil.copyfile(source, out/target)
    shutil.copyfile(workstation.__file__, out/'workstation.py')
    shutil.copyfile(Path(__file__).with_name('client.py'), out/'client.py')
    (out/'desktop.txt').write_text(shlex.split(desktop.peer_command())[-1])
    shutil.copyfile(compiler.__file__, out/'compiler.py')
    shutil.copyfile(Path(__file__).with_name('router.py'), out/'router.py')
    (out/'projects.json').write_text(json.dumps({k:v[0] for k,v in fixtures().items()}))
    (out/'long.json').write_text(json.dumps(workstation.expanded(tasks()[0]['prompt'])))
    (out/'traces.json').write_text(json.dumps(cases()))
    (out/'tasks.json').write_text(json.dumps(tasks()))
    (out/'run').write_text('''#!/bin/bash
set -eu
umask 077
dir=$(cd "$(dirname "$0")" && pwd)
trap 'echo "$?" > "$dir/exit"' EXIT
cd "$HOME/.local/share/ga1a-os/current"
python3 -EsBu -c 'import sys, runpy; sys.path.append(sys.argv[1]); runpy.run_module("client" if sys.argv[2:] == ["workstation"] else "trial", run_name="__main__")' "$dir" "$@"
''')


if __name__ == '__main__':
    build(Path(sys.argv[1]))
