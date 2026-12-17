"""Reuse the pinned Round 96 models and supervised owner restoration."""
import json
from pathlib import Path
import shutil
import sys
from hashlib import sha256
from jetson.ista96.bundle import manifest
from jetson.ista97.bundle import replace
from jetson.ista99 import bundle as paired
from jetson.ista107.bundle import check_owner
from quality.ista108.tasks import schedule

HERE = Path(__file__).resolve().parent


SCHEDULE = '58b9c9555bda4ccc7a5163299e1e44c9732b6e76bc455ab18724b8e17a719d41'
PARENT = 'ista107'
RECEIPT = '3c2ee57c98fe94d2d6308bcab034fb6fe6d698694f7a573fa68d5fcf8b975ce4'


def build(out):
    parent,receipt = PARENT,RECEIPT
    paired.build(out)
    (out/'link.py').unlink()
    shutil.copyfile(HERE/'client.py',out/'client.py')
    (out/'tasks.json').write_text(json.dumps(schedule()))
    if sha256((out/'tasks.json').read_bytes()).hexdigest() != SCHEDULE:
        raise ValueError('Recheck the frozen specialist prompts')
    trial = out/'trial.py'
    src = replace(trial.read_text(), "    if mode == 'new':\n        cuda = HERE/'full'",
                  f"    if mode == 'tuned':\n        cuda = ROOT/'{parent}/full'")
    src = src[:src.index('def syntax_digest')] + src[src.index('def run('):]
    src = src[:src.index('    tasks = ')] + src[src.index('    cmd, env, paths = launch('):]
    src = src[:src.index('        measure(log, SMOKE')] + '''        from client import measure
        for budget in (0,512):
            measure(dict(name='digit', kind='smoke', arm='smoke', budget=budget,
                         limit=768, prompt=SMOKE[1]),log)
        for job in spec:
            measure(job,log)
''' + src[src.index('        dispatch = sorted'):]
    src = src[:src.index("        if extra !=")] + r"""        gates = sorted(set(re.findall(r'ISTA_GATE (\w+ mode=\d+)', log.read_text())))
""" + src[src.index('        record = dict(mode=mode,'):]
    trial.write_text(replace(src,'extra=extra, startup_s=', 'extra=extra, gates=gates, startup_s='))
    run = out/'run'
    check_owner(run)
    shell = run.read_text().split('python3 -B tune/monitor.py "$out/link.csv"')[0]
    shell = replace(shell, 'exec 9>runs/lock',f'''control_check() {{
    (cd {parent}/full && echo "{receipt}  qualification.txt" | sha256sum --quiet -c - && sha256sum --quiet -c qualification.txt)
}}
control_check
exec 9>runs/lock''')
    shell = replace(shell,'(cd "$d/full" && sha256sum --quiet -c qualification.txt)','control_check')
    run.write_text(shell+'arm 0 control 4 0\narm 1 tuned 4 0\n')
    (out/'inputs.sha256').write_text(manifest(out,[p.name for p in out.iterdir() if p.name!='inputs.sha256']))


if __name__ == '__main__':
    build(Path(sys.argv[1]))
