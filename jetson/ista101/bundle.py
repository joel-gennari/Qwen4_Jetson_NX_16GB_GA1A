"""Alternate the current ISTA control and a single added gate specialisation."""
from pathlib import Path
import shutil
import sys

from jetson.ista97.bundle import replace
from jetson.ista99 import bundle as previous
from jetson.ista101 import link

HERE = Path(__file__).resolve().parent
CONTROL = 'ista99'
GATES = ([], ['IQ2_XS mode=5'])


def build(out, control=CONTROL, gates=GATES, linker=link, gate_file=None):
    previous.build(out)
    (out/'link.py').rename(out/'original.py')
    shutil.copyfile(linker.__file__, out/'link.py')
    gate = gate_file or HERE.parents[1]/'dot-experiment/ista100/gate.cuh'
    shutil.copyfile(gate,out/(linker.NAME+'.cuh'))
    trial = out/'trial.py'
    src = replace(trial.read_text(), "GPU = ROOT/'dot-experiment/down72/full'", f"GPU = ROOT/'{control}/full'")
    src = replace(src, "if extra != (['iq3s mode=7'] if mode == 'new' else []):", f"""gates = sorted(set(re.findall(r'ISTA_GATE (\\w+ mode=\\d+)', log.read_text())))
        if gates != ({gates[1]!r} if mode == 'new' else {gates[0]!r}):
            raise ValueError('Wrong gate dispatch')
        if extra != ['iq3s mode=7']:""")
    trial.write_text(replace(src, 'extra=extra, startup_s=', 'extra=extra, gates=gates, startup_s='))
    run = out/'run'
    shell = replace(run.read_text(), 'exec 9>runs/lock', f'''control_check() {{
    (cd {control}/full && echo "{linker.RECEIPT}  qualification.txt" | sha256sum --quiet -c - && sha256sum --quiet -c qualification.txt)
}}
control_check
exec 9>runs/lock''')
    shell = replace(shell, '    echo "Starting', '    control_check\n    echo "Starting')
    run.write_text(shell)
    (out/'inputs.sha256').write_text(previous.bundle.manifest(out, [p.name for p in out.iterdir()
                                                                   if p.name != 'inputs.sha256']))


if __name__ == '__main__':
    build(Path(sys.argv[1]))
