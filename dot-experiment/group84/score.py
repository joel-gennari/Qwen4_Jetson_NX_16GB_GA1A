"""Compare four vs two rows on the original route distribution, separately per seed."""
from hashlib import sha256
import json
from pathlib import Path
import runpy
from statistics import median
import sys

SOURCE = Path(__file__).resolve().parent.parent / 'group15/score.py'
if sha256(SOURCE.read_bytes()).hexdigest() != '04b648b2a6804e7bcd82ec588c1ab4621696fa73e8fa8d8912b091f799619f1b':
    raise ValueError('Recheck group15 scoring')
prior = runpy.run_path(str(SOURCE))
MODES, WEIGHTS, pairs, groups = (prior[k] for k in ('MODES', 'WEIGHTS', 'pairs', 'groups'))


def score(raw):
    lines = iter(raw.splitlines())
    resources = []
    for mode in range(2):
        tag, index, regs, shared, local = next(lines, '').split()
        if ((tag, int(index)) != ('resources', mode) or int(regs) < 1
                or int(shared) < 1536 or int(local) < 0):
            raise ValueError('Kernel resources')
        resources.append(dict(rows=2+2*mode, registers=int(regs), shared=int(shared), local=int(local)))

    data, reductions = {}, []
    eligible = True
    comparisons = 0
    for seed in range(2):
        for n in (0, *WEIGHTS, 40):
            for skew in range(1 + int(n in WEIGHTS)):
                if next(lines, '') != f'parity {seed} {n} {skew} {pairs(n,skew)} 20480':
                    raise ValueError('Missing parity or wrong pairing')
                comparisons += 20480
                if not n:
                    continue
                samples = []
                for i in range(20):
                    row = next(lines, '').split()
                    if len(row) != 7 or row[:5] != ['timing', str(seed), str(n), str(skew), str(i)]:
                        raise ValueError('Timing sequence')
                    sample = tuple(map(int, row[5:]))
                    if min(sample) <= 0:
                        raise ValueError('Invalid timing')
                    samples.append(sample)
                data[seed,n,skew] = tuple(map(median, zip(*samples)))
        ratios = groups(data, seed, 1)
        eligible &= all(r <= .95 for r in ratios[:3]) and ratios[3] <= 1
        reductions.append(dict(zip(('weighted','balanced24','skew24','distinct40'),
                                   (round(100*(1-x), 4) for x in ratios))))
    if list(lines) != ['complete']:
        raise ValueError('Incomplete probe')
    return dict(eligible=eligible, comparisons=comparisons, resources=resources,
                reductions_pct=reductions)


if __name__ == '__main__':
    print(json.dumps(score(Path(sys.argv[1]).read_text()), indent=2))
