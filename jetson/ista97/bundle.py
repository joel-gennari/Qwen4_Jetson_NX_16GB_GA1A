"""Package the isolated matched profile using the Round 96 safety checks."""
from pathlib import Path
import shutil
import sys

from jetson.ista96 import bundle

HERE = Path(__file__).resolve().parent


def replace(text, before, after):
    if text.count(before) != 1:
        raise ValueError("Round 96 launcher changed, review before continuing")
    return text.replace(before, after)


def build(out):
    bundle.build(out)
    for name in ("capture.py", "verify.py"):
        shutil.copyfile(HERE/name, out/name)
    run = out/"run"
    shell, marker, _ = run.read_text().partition('case "$stage" in')
    if not marker:
        raise ValueError("Missing stage switch")
    shell = replace(shell, "screen|paired|depth|probe", "profile")
    shell = replace(shell, '(cd ista96 && sha256sum -c weights.sha256)\n    sha256sum -c "$d/control.sha256"',
                    'python3 -B tune/monitor.py "$out/verify.csv" python3 -B "$d/verify.py"')
    shell = replace(shell, 'python3 -B "$d/trial.py"', 'python3 -B "$d/capture.py"')
    shell = replace(shell, 'exec 9>runs/lock', '''[[ $ctx:$batch:$depth:$draft == 2048:128:4:Q8_0 ]]
nsys --version
grep -Fq "$PWD/router/r88/" "/proc/$(cat logs/server.pid)/maps"
exec 9>runs/lock''')
    shell = replace(shell, '    echo "$rc" > "$out/exit"', '''    grep -Fq "$PWD/router/r88/" "/proc/$(cat logs/server.pid)/maps"
    idle
    echo "$rc" > "$out/exit"''')
    run.write_text(shell + 'arm 0 control 4 0\narm 1 tuned 4 0\n')
    (out/"inputs.sha256").write_text(bundle.manifest(out, [p.name for p in out.iterdir()
                                                           if p.name != "inputs.sha256"]))


if __name__ == "__main__":
    build(Path(sys.argv[1]))
