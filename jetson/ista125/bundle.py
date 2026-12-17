"""Profile the existing isolated library without rebuilding or modifying it."""
from pathlib import Path
import sys

from jetson.ista96.bundle import manifest
from jetson.ista97.bundle import replace
from jetson.ista99 import bundle as paired
from jetson.ista107.bundle import check_owner

HERE = Path(__file__).resolve().parent
CONTROL = 'ista124'


def build(out):
    from jetson.ista125.pin import RECEIPT
    paired.build(out)
    (out/'link.py').unlink()
    run = out/'run'
    text = run.read_text().split('python3 -B tune/monitor.py "$out/link.csv"')[0]
    text = replace(text, 'exec 9>runs/lock', f'''control_check() {{
    (cd {CONTROL}/full && echo "{RECEIPT}  qualification.txt" | sha256sum --quiet -c - && sha256sum --quiet -c qualification.txt)
}}
nsys --version
control_check
exec 9>runs/lock''')
    text = replace(text,'(cd "$d/full" && sha256sum --quiet -c qualification.txt)','control_check')
    run.write_text(replace(text,'"$d/trial.py"','"$d/capture.py"')+'arm 0 tuned 4 0\n')
    check_owner(run)
    trial = out/'trial.py'
    trial.write_text(replace(trial.read_text(), "GPU = ROOT/'dot-experiment/down72/full'", f"GPU = ROOT/'{CONTROL}/full'"))
    capture = (HERE.parent/'ista97/capture.py').read_text()
    capture = replace(capture, '        record = dict(mode=mode,', r'''        extensions = {}
        for key, marker in [('extra','DOWN98'), ('gates','GATE'), ('dense','DENSE')]:
            extensions[key] = sorted(set(re.findall(r'ISTA_'+marker+r' (\w+ mode=\d+)', content.decode(errors='replace'))))
        record = dict(**extensions, mode=mode,''')
    (out/'capture.py').write_text(capture)
    (out/'inputs.sha256').write_text(manifest(out,[p.name for p in out.iterdir() if p.name!='inputs.sha256']))


if __name__ == '__main__':
    build(Path(sys.argv[1]))
