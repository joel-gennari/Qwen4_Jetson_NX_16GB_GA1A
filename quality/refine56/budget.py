"""Development-only repeat. Change only the repair solver cap to 384."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys

if __package__:
    from . import client as frozen, prepare, tasks
else:
    import frozen56 as frozen
    import tasks


def stage(path):
    out = Path(path).resolve()
    prepare.prepare(out)
    (out/'client.py').rename(out/'frozen56.py')
    shutil.copyfile(Path(__file__), out/'client.py')
    with (out/'inputs.sha256').open('w') as sums:
        for file in sorted(out.iterdir()):
            if file.name != 'inputs.sha256':
                print(hashlib.sha256(file.read_bytes()).hexdigest(), file.name, sep='  ', file=sums)


def repeat(call):
    def longer(messages, limit, calls):
        frozen.require(limit in (64,128), 'unexpected original cap')
        return call(messages, 384 if limit==64 else limit, calls)
    repairs = []
    for i, task in enumerate(tasks.REPAIRS):
        k = i%3
        for arm in tasks.ARMS[k:]+tasks.ARMS[:k]:
            repairs.append(tasks.repair(task, arm, longer))
    return repairs


def run(root):
    parent = Path(f'/proc/{os.getppid()}/cmdline').read_bytes().split(b'\0')
    frozen.require(parent[1:3] == [b'-B',os.fsencode(root/'worker.py')], 'use guarded launcher')
    lab = frozen.Trial(root)
    lab.idle()
    frozen.slot.telemetry(root)
    frozen.require(lab.read('health')['status']=='ok', 'health')
    # The isolated manager requires a successful smoke check. Use a non-generating
    # template and tokenizer round trip, leaving all prior scoring runs untouched.
    ids = lab.tokens([frozen.slot.turn('user','Check template.')], 384)
    frozen.require(0 < len(ids) < 32768-384, 'tokenizer')
    rows = repeat(lab.call)
    lab.idle()
    print(json.dumps(dict(smoke_passed=True, ok=True, solver_cap=384, repairs=rows,
                          guard=frozen.slot.telemetry(root)),allow_nan=False),flush=True)


if __name__ == '__main__':
    if __package__:
        stage(sys.argv[1])
    else:
        run(Path(sys.argv[1]))
