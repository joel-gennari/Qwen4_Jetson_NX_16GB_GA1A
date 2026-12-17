"""Match the usual six timing blocks and collect two more thinking repairs per arm."""
import json
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory

from jetson.ista96.bundle import manifest
from jetson.ista97.bundle import replace
from jetson.ista99 import bundle as paired
from jetson.ista107.bundle import check_owner
from jetson.ista124 import bundle as old, variant
from jetson.ista125.pin import RECEIPT
from jetson.ista129 import link
from quality.ista126 import bundle as repairs

CONTROL = 'ista124'
GATES = (old.GATES[1],old.GATES[1])
MARKERS = old.MARKERS
DOWNS = variant.DOWNS


def build(out):
    if link.RECEIPT != RECEIPT:
        raise ValueError('Different control')
    paired.build(out)
    (out/'link.py').rename(out/'original.py')
    shutil.copyfile(link.__file__,out/'link.py')
    with TemporaryDirectory() as d:
        repair = Path(d)/'trial'
        repairs.build(repair)
        shutil.copyfile(repair/'client.py',out/'client.py')
        shutil.copyfile(repair/'tasks.json',out/'thinking.json')
    trial = out/'trial.py'
    src = replace(trial.read_text(),"GPU = ROOT/'dot-experiment/down72/full'",f"GPU = ROOT/'{CONTROL}/full'")
    src = replace(src,"        if extra != (['iq3s mode=7'] if mode == 'new' else []):",r"""        gates = sorted(set(re.findall(r'ISTA_GATE (\w+ mode=\d+)', log.read_text())))
        dense = sorted(set(re.findall(r'ISTA_DENSE (\w+ mode=\d+)', log.read_text())))
        four = 'GA1A_GROUP84 rows=4' in log.read_text()
        if four != (mode=='new'):
            raise ValueError('Wrong four-row dispatch')
        (out/f'{index}.rows').write_text(('4' if four else '2')+'\n')
        from client import measure as thinking
        from contextlib import redirect_stdout
        jobs = json.loads((HERE/'thinking.json').read_text())
        with (out/f'{index}.thinking').open('x') as f, redirect_stdout(f):
            for job in jobs[2*block:2*block+2]:
                thinking(job,log)
""" + f"        if (gates,dense,extra) != {(GATES[1],MARKERS[1],DOWNS[1])!r}:")
    trial.write_text(replace(src,'extra=extra, startup_s=', 'extra=extra, gates=gates, dense=dense, startup_s='))
    run = out/'run'
    shell = replace(run.read_text(),'exec 9>runs/lock',f'''control_check() {{
    (cd {CONTROL}/full && echo "{RECEIPT}  qualification.txt" | sha256sum --quiet -c - && sha256sum --quiet -c qualification.txt)
}}
control_check
exec 9>runs/lock''')
    run.write_text(replace(shell,'    echo "Starting','    control_check\n    echo "Starting'))
    check_owner(run)
    (out/'inputs.sha256').write_text(manifest(out,[p.name for p in out.iterdir() if p.name!='inputs.sha256']))


if __name__=='__main__':
    build(Path(sys.argv[1]))
