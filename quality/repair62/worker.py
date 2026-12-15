"""Private guarded Jetson worker. Save visible code only for the supervised test."""
import hashlib
import json
from pathlib import Path

from manager import BUNDLE, require
import worker52
import worker61


def stock_loaded(pid):
    libs = {line.rsplit(None, 1)[-1] for line in Path(f'/proc/{pid}/maps').read_text().splitlines()}
    for line in (BUNDLE/'boost.sha256').read_text().splitlines():
        _, path = line.split('  ')
        if 'libggml-cuda' in path:
            require(str(Path(path).resolve()) not in libs, 'Unexpected CUDA override')
            path = 'llama.cpp/build/bin/libggml-cuda.so.1.2.0'
        if '.so' in path:
            require(str(Path(path).resolve()) in libs, 'Unexpected library')


def launch(arm):
    args, env = worker52.launch()
    if arm == 'A':
        cuda, rest = env['LD_LIBRARY_PATH'].split(':', 1)
        require(cuda.endswith('/group15/full'), 'Unexpected boost path')
        env['LD_LIBRARY_PATH'] = rest
    elif arm == 'C':
        args[args.index('--spec-draft-n-max')+1] = '3'
    else:
        require(arm == 'B', 'Unknown arm')
    return args, env


def speed(job, log, boost, diagnostic):
    row, answer = worker61.generate(job, log, boost, thinking=False, limit=192)
    require(not row['thought'] and answer and row['proposed'] > 0, 'Invalid speed sample')
    return dict(row, sha256=hashlib.sha256(answer.encode()).hexdigest())


def code(job, log, boost, diagnostic):
    row, answer = worker61.generate(job, log, boost)
    return dict(row, answer=answer)


def main():
    worker61.guard()
    schedule = json.loads((BUNDLE/'schedule.json').read_text())
    measure = {'speed': speed, 'code': code, 'format': worker61.call}[schedule['mode']]
    stats = {}
    for index, (quant, arm, jobs) in enumerate(schedule['plan']):
        tag = f'{index}-{quant}-{arm}'
        stats[tag] = worker61.run(quant, True, jobs, tag=tag, measure=measure,
                                  launch=lambda: launch(arm),
                                  check_loaded=stock_loaded if arm == 'A' else worker61.manager.loaded)
    (BUNDLE/'stats.json').write_text(json.dumps(stats))


if __name__ == '__main__':
    main()
