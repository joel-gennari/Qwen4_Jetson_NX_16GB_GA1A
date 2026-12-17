"""Package the single guarded Round 124 stock task and private host instrumentation."""
from pathlib import Path
import shutil
import sys

from jetson.ista96.bundle import manifest
from jetson.ista97.bundle import replace
from jetson.ista125 import bundle as prior

HERE = Path(__file__).resolve().parent


def build(out):
    prior.build(out)
    (out/'capture.py').unlink()
    for name in ('trace.cpp', 'analyze.py'):
        shutil.copyfile(HERE/name, out/name)

    trial = out/'trial.py'
    t = trial.read_text()
    t = replace(t, "    tasks = spec['blocks'][block]\n    kinds = ['long', 'long', 'edit']",
                """    task = spec['blocks'][block][0]
    if task[0] != 'stock' or mode != 'tuned' or index != 0 or block != 0:
        raise ValueError('Unexpected task')""")
    t = replace(t, "    log = out/f'{index}.log'", """    trace = (out/'trace.so').resolve(strict=True)
    if env.get('LD_PRELOAD') or env.get('ISTA128_TRACE'):
        raise ValueError('Unexpected inherited instrumentation')
    env.update(LD_PRELOAD=str(trace), ISTA128_TRACE=str(out.resolve()/'events.private'))
    log = out/f'{index}.log'""")
    t = replace(t, 'ready(proc, paths, context)\n        startup', 'ready(proc, paths+[trace], context)\n        startup')
    t = replace(t, """        for kind, task in zip(kinds, tasks, strict=True):
            measure(log, task, kind, mode == 'stock', index)""", """        begin = time.monotonic_ns()
        measure(log, task, 'long', False, index)
        end = time.monotonic_ns()
        (out/'window.private').write_text(f'{begin} {end}')""")
    t = replace(t, """        if extra != (['iq3s mode=7'] if mode == 'new' else []):
            raise ValueError('IQ3_S dispatch mismatch')
        record = dict(mode=mode,""", r"""        gates = sorted(set(re.findall(r'ISTA_GATE (\w+ mode=\d+)', log.read_text())))
        dense = sorted(set(re.findall(r'ISTA_DENSE (\w+ mode=\d+)', log.read_text())))
        record = dict(preload_sha256=sha256(trace.read_bytes()).hexdigest(),
                      gates=gates, dense=dense, mode=mode,""")
    t = replace(t, '            proc.wait(25)', """            if proc.wait(25) != 0:
                raise RuntimeError('Need clean exit to close host trace')""")
    trial.write_text(t)

    run = out/'run'
    s = replace(run.read_text(), 'nsys --version', """[[ -z ${LD_PRELOAD:-} && -z ${ISTA128_TRACE:-} ]]
test -x /usr/bin/addr2line
command -v g++ >/dev/null""")
    s = replace(s, '"$d/capture.py"', '"$d/trial.py"')
    s = replace(s, 'arm 0 tuned 4 0', '''python3 -B tune/monitor.py "$out/build.csv" g++ -std=c++17 -O2 -fno-omit-frame-pointer \\
    -fPIC -shared -Wl,-z,defs "$d/trace.cpp" -ldl -o "$out/trace.so" >"$out/build.log" 2>&1
arm 0 tuned 4 0
control_check
python3 -B tune/monitor.py "$out/reduce.csv" python3 -B "$d/analyze.py" "$out" > "$out/host.json"''')
    run.write_text(s)
    (out/'inputs.sha256').write_text(manifest(out, [p.name for p in out.iterdir() if p.name!='inputs.sha256']))


if __name__ == '__main__':
    build(Path(sys.argv[1]))
