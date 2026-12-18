"""Export frozen requests and pinned transport only, excluding grades and answers."""
from pathlib import Path
import json
import shlex
import shutil
import sys

from ga1a_os import desktop, ista_session
from jetson.ista132 import probe, workstation
from jetson.ista133 import router
from jetson.prefix87 import trial as compiler
from quality.ista131.bundle import tasks


TRADED = ('dispatch_wait', 'stock_batches', 'highlight', 'migration_order', 'choose_jobs', 'rain_units')


DERIVE = ('Derive the simplest correct solution from the written requirements first. '
          'Treat the existing implementation as untrusted. Check your solution on an input '
          'where that implementation fails. Use basic Python operations.')


def derive(jobs):
    return [dict(job, prompt=job['prompt']+'\n\n'+DERIVE) for job in jobs]


def traded():
    jobs = [job for job in tasks() if job['name'] in TRADED]
    if tuple(job['name'] for job in jobs) != TRADED:
        raise ValueError('Recheck the six changed solves')
    return jobs


def build(out, *, validation=False):
    out.mkdir(mode=0o700)
    for source, name in [(ista_session.__file__, 'peer.py'), (probe.__file__, 'probe.py'),
                         (Path(__file__).parents[1]/'ista133/trial.py', 'trial.py'),
                         (compiler.__file__, 'compiler.py'), (router.__file__, 'previous.py'),
                         (Path(__file__).with_name('router.py'), 'router.py'),
                         (Path(__file__).with_name('study.py'), 'study.py')]:
        shutil.copyfile(source, out/name)
    (out/'tasks.json').write_text(json.dumps(tasks()))
    (out/'traded.json').write_text(json.dumps(traded()))
    (out/'derive.json').write_text(json.dumps(derive(traded())))
    shutil.copyfile(workstation.__file__,out/'workstation.py')
    shutil.copyfile(Path(__file__).with_name('client.py'),out/'client.py')
    (out/'desktop.txt').write_text(shlex.split(desktop.peer_command())[-1])
    if validation:
        from quality.ista134 import tasks as fresh
        from jetson.ista133.traces import cases
        (out/'fresh.json').write_text(json.dumps(fresh()))
        (out/'traces.json').write_text(json.dumps(cases()))
    (out/'run').write_text('''#!/bin/bash
set -eu
umask 077
dir=$(cd "$(dirname "$0")" && pwd)
trap 'echo "$?" > "$dir/exit"' EXIT
cd "$HOME/.local/share/ga1a-os/current"
python3 -EsBu -c 'import sys, runpy; sys.path.append(sys.argv[1]); runpy.run_module("client" if sys.argv[2:] == ["workstation"] else "study", run_name="__main__")' "$dir" "$@"
''')


if __name__ == '__main__':
    if sys.argv[2:] not in ([], ['--validation']):
        raise ValueError('Use a new folder and optional --validation')
    build(Path(sys.argv[1]), validation=bool(sys.argv[2:]))
