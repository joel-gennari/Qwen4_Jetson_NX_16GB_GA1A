"""Prepare only synthetic requests. Never send reference code or hidden checks."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

from jetson.snapshot52 import prepare as launcher
from quality.repair62 import speed
from quality.variants61.prepare import jobs as choices

HERE = Path(__file__).resolve().parent
STOCK = 'llama.cpp/build/bin/libggml-cuda.so.1.2.0'


def schedule(mode):
    if mode == 'speed':
        tasks = speed.jobs()
        return [('IQ2_XXS', arm, [tasks[i] for i in ids]) for arm, ids in
                [('A', [0]), ('B', [0]), ('C', [0, 1]), ('B', [1]),
                 ('A', [1, 2]), ('B', [2]), ('C', [2])]]
    if mode == 'format':
        return [('IQ1_M', 'B', [j for j in choices() if not j['example'] and
                                j['id'] in ('caption', 'ledger', 'paint', 'manifest')])]
    if mode == 'code':
        from quality.repair62.cases import jobs
        return [(q, 'B', jobs()) for q in ('IQ1_M', 'IQ2_XXS')]
    raise ValueError(mode)


def prepare(out, mode):
    plan = schedule(mode)
    launcher.prepare(out)
    (out/'worker.py').rename(out/'worker52.py')
    for src, dest in [(HERE.parent/'variants61/worker.py', 'worker61.py'),
                      (HERE.parent/'response_format.py', 'response_format.py'),
                      (HERE/'worker.py', 'worker.py')]:
        shutil.copyfile(src, out/dest)
    pinned = HERE.parents[1]/'snapshots/2026-12-12-boost/runtime.sha256'
    stock, = [line for line in pinned.read_text().splitlines() if line.endswith('  ./'+STOCK)]
    with (out/'runtime.sha256').open('a') as stream:
        print(stock, file=stream)
    (out/'schedule.json').write_text(json.dumps(dict(mode=mode, plan=plan), ensure_ascii=False))
    with (out/'inputs.sha256').open('w') as sums:
        for path in sorted(out.iterdir()):
            if path.name != 'inputs.sha256':
                print(hashlib.sha256(path.read_bytes()).hexdigest(), path.name, sep='  ', file=sums)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=('format', 'speed', 'code'))
    parser.add_argument('out', type=Path)
    args = parser.parse_args()
    prepare(args.out, args.mode)
