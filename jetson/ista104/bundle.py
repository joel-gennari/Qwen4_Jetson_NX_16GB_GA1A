"""One monitored compilation and one diagnostic profile on the idle reference."""
import argparse
import json
from pathlib import Path
import shutil

from jetson.ista97.bundle import replace
from jetson.ista99 import bundle as previous
from jetson.ista104 import link

HERE = Path(__file__).resolve().parent


def build(out, control, receipt, commands, gates):
    pins = link.config(control, receipt, commands, gates)
    previous.build(out)
    (out/"link.py").rename(out/"original.py")
    for name in ("link.py", "counter.inc", "observe.py"):
        shutil.copyfile(HERE/name, out/name)
    (out/"control.json").write_text(json.dumps(pins, indent=2, sort_keys=True)+"\n")
    trial = out/"trial.py"
    trial.write_text(replace(trial.read_text(), "GPU = ROOT/'dot-experiment/down72/full'", "GPU = HERE/'full'"))
    capture = (HERE.parent/"ista97/capture.py").read_text()
    capture = replace(capture, "import trial", "import trial\nimport observe")
    capture = replace(capture, "profile_exit=rc,", "diagnostic=observe.collect(content), profile_exit=rc,")
    (out/"capture.py").write_text(capture)
    # Transfer just the synthetic stock timing prompt.
    spec = previous.bundle.schedule()
    (out/"tasks.json").write_text(json.dumps(dict(blocks=[[spec["blocks"][0][0]]])))
    run = out/"run"
    shell, marker, arms = run.read_text().partition("\narm 0 tuned 4 0\n")
    if not marker or arms.count("arm ") != 5:
        raise ValueError("Unexpected Round 99 launcher")
    shell = replace(shell, 'python3 -B "$d/trial.py"', 'python3 -B "$d/capture.py"')
    shell = replace(shell, 'exec 9>runs/lock', f'''control_check() {{
    (cd {control}/full && echo "{receipt}  qualification.txt" | sha256sum --quiet -c - &&
        echo "{commands}  commands.txt" | sha256sum --quiet -c - && sha256sum --quiet -c qualification.txt)
}}
nsys --version
[[ ! -e "$d/full" ]]
control_check
exec 9>runs/lock''')
    shell = replace(shell, './qwen4 stop', '''./qwen4 stop
if pgrep -x llama-server >/dev/null || [[ -n $(ss -lntH 'sport = :18094') ]]; then exit 1; fi
cp "$d/control.json" "$out/control.json"''')
    shell += f'''
cp {control}/full/qualification.txt "$out/parent.sha256"
cp "$d/full/geometry.json" "$out/geometry.json"
control_check
arm 0 tuned 4 0
control_check
'''
    # A live session can start while the 6 files are being hashed. Check
    # before spending shared I/O bandwidth and again under lock at cutover.
    start = shell.index('idle() {')
    end = shell.index('restore() {',start)
    functions, check = shell[start:end].split('\nidle\n')
    preflight = functions + '\nowner_idle() {\nidle\n' + check + '}\n'
    shell = shell[:start] + 'owner_idle\n' + shell[end:]
    shell = replace(shell, 'identity > "$out/identity"',
                    'release=$HOME/.local/share/ga1a-os/current\n' + preflight
                    + 'owner_idle\nidentity > "$out/identity"')
    run.write_text(shell)
    files = [p.name for p in out.iterdir() if p.name != "inputs.sha256"]
    (out/"inputs.sha256").write_text(previous.bundle.manifest(out, files))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--control", required=True)
    parser.add_argument("--receipt", required=True, help="SHA-256 of the private qualification.txt")
    parser.add_argument("--commands", required=True, help="SHA-256 of the private commands.txt")
    parser.add_argument("--gate", action="append", nargs=2, default=[], metavar=("FORMAT", "MODE"))
    args = parser.parse_args()
    gates = {name: int(mode) for name, mode in args.gate}
    if len(gates) != len(args.gate):
        parser.error("Duplicate gate")
    build(args.out, args.control, args.receipt, args.commands, gates)
