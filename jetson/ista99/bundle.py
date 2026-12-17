"""Guarded A/B test. Only the IQ3_S down kernel changes."""
import json
from pathlib import Path
import shutil
import sys

from jetson.ista96 import bundle
from jetson.ista97.bundle import replace

HERE = Path(__file__).resolve().parent
MODES = ('tuned','new','new','tuned','tuned','new')


def build(out):
    bundle.build(out)
    shutil.copyfile(HERE/'link.py', out/'link.py')
    shutil.copyfile(HERE.parent/'ista97/verify.py', out/'verify.py')
    tasks = dict(blocks=[block[:3] for block in bundle.schedule()['blocks']])
    (out/'tasks.json').write_text(json.dumps(tasks))
    trial = out/'trial.py'
    src = replace(trial.read_text(), '    libs = [cuda/', '''    if mode == 'new':
        cuda = HERE/'full'
    libs = [cuda/''')
    src = replace(src, "    tasks = spec['probes'] if block == -1 else spec['blocks'][block]", "    tasks = spec['blocks'][block]")
    src = replace(src, "    kinds = ['probe']*3 if block == -1 else ['long', 'long', 'edit'] + ['repair']*4",
                  "    kinds = ['long', 'long', 'edit']")
    src = replace(src, '        ready(proc, paths, context)', '''        start = time.monotonic()
        ready(proc, paths, context)
        startup = time.monotonic()-start''')
    src = replace(src, '        record = dict(mode=mode,', '''        extra = sorted(set(re.findall(r'ISTA_DOWN98 (\\w+ mode=\\d+)', log.read_text())))
        if extra != (['iq3s mode=7'] if mode == 'new' else []):
            raise ValueError('IQ3_S dispatch mismatch')
        record = dict(mode=mode, extra=extra, startup_s=round(startup,4),''')
    trial.write_text(src)
    shell = (out/'run').read_text().split('case "$stage" in')[0]
    shell = shell[:shell.index('stage=$2')] + 'ctx=2048\nbatch=128\ndraft=Q8_0\n' + shell[shell.index('(cd "$d"'):]
    shell = replace(shell, '(cd ista96 && sha256sum -c weights.sha256)\n    sha256sum -c "$d/control.sha256"',
                    'python3 -B tune/monitor.py "$out/verify.csv" python3 -B "$d/verify.py"')
    mapped = 'grep -Fq "$PWD/router/r88/" "/proc/$(cat logs/server.pid)/maps"'
    shell = replace(shell, 'exec 9>runs/lock', mapped+'\nexec 9>runs/lock')
    shell = replace(shell, '    echo "$rc" >', '    '+mapped+'\n    idle\n    echo "$rc" >')
    shell = replace(shell, '    echo "Starting', '''    (cd "$d/full" && sha256sum --quiet -c qualification.txt)
    echo "Starting''')
    shell += '''python3 -B tune/monitor.py "$out/link.csv" python3 -B "$d/link.py" >"$out/link.log" 2>&1
cp "$d/full/qualification.txt" "$out/qualification.txt"
'''
    shell += ''.join(f'arm {i} {mode} 4 {i//2}\n' for i, mode in enumerate(MODES))
    (out/'run').write_text(shell)
    (out/'inputs.sha256').write_text(bundle.manifest(out, [p.name for p in out.iterdir()
                                                          if p.name != 'inputs.sha256']))


if __name__ == '__main__':
    build(Path(sys.argv[1]))
