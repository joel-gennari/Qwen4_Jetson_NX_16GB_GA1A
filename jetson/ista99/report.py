"""Recheck cold runs against each other and the original ISTA answers."""
import csv
import json
from pathlib import Path
from statistics import median
import sys

from ista.check import LAB
from jetson.ista96.report import require, stats
from jetson.ista99.bundle import MODES
from jetson.stock73.report import edit_hash, requests


def guard(path):
    with path.open() as f:
        rows = list(csv.DictReader(f))
    low = min(int(r['available_MiB']) for r in rows)
    peak = max(float(r['max_C']) for r in rows)
    require(low >= 1200 and 0 < peak < 75, 'Guard violation')
    return dict(min_MiB=low, max_C=peak)


def parity(a, b):
    return (all(a[k] == b[k] for k in ('case','kind','route','prompt_sha256','sha256','finish','correct'))
            and a.get('ast') == b.get('ast')
            and all(a['timings'][k] == b['timings'][k] for k in
                    ('cache_n','prompt_n','predicted_n','draft_n','draft_n_accepted')))


def arm(root, i, mode, *, control=None, gates=None, dense=None, downs=None, engine=False):
    require((root/f'{i}.exit').read_text().strip() == '0', 'Incomplete arm')
    cfg = json.loads((root/f'{i}.json').read_text())
    original = LAB/'pairs'/str((1,2,5)[i//2])
    expected = json.loads(original.with_suffix('.json').read_text())
    expected.update(mode=mode, extra=[])
    if mode == 'new':
        expected['extra'] = ['iq3s mode=7']
        expected['loaded'][0] = root.parent.name+'/full/candidate.so'
    if control is not None:
        expected.update(extra=['iq3s mode=7'], gates=gates[mode == 'new'])
        if mode == 'tuned' or engine:
            expected['loaded'][0] = control+'/full/candidate.so'
    if engine and mode == 'new':
        expected['loaded'][1] = root.parent.name+'/full/libllama.so.1'
    if downs is not None:
        expected['extra'] = downs[mode == 'new']
    if dense is not None:
        expected['dense'] = dense[mode == 'new']
    startup = cfg.pop('startup_s')
    require(cfg == expected and 0 < startup <= 181, 'Check libraries or configuration')
    old = list(map(json.loads, original.with_suffix('.jsonl').read_text().splitlines()[:4]))
    rows = list(map(json.loads, (root/f'{i}.jsonl').read_text().splitlines()))
    for r, frozen in zip(rows, old, strict=True):
        t = r['timings']
        require(r['index'] == i and not t['cache_n'] and 0 < r['first_s'] <= r['total_s']
                and 0 < t['predicted_ms'] <= 1000*r['total_s']
                and 0 < t['predicted_n'] <= 2048-t['prompt_n'], 'Invalid timing')
        require(all(r[k] == frozen[k] for k in ('kind','case','route','prompt_sha256'))
                and t['prompt_n'] == frozen['timings']['prompt_n'], 'Unmatched request')
    require(rows[0]['correct'] and rows[0]['finish']=='stop', 'Smoke failed')
    return rows, [r['case'] for r, f in zip(rows,old) if not parity(r,f)], dict(
        mode=mode, startup_s=startup, **guard(root/f'{i}.csv'))


def aggregate(rows, edits):
    long = [r for r in rows if r['kind'] == 'long']
    short = [r for r in rows if r['kind'] == 'edit']
    require(len(long) == 6 and len(short) == 3, 'Unexpected totals')
    speed = stats(long)
    passes = speed['proposed'] // 4
    require(4*passes == speed['proposed'] and passes == speed['tokens']-6-speed['accepted'],
            'Check drafting')
    speed.update(pairs_tps=[stats(long[i:i+2])['generation_tps'] for i in (0,2,4)],
                 passes=passes, ms_per_pass=round(1000*speed['generation_s']/passes, 3),
                 median_first_s=round(median(r['first_s'] for r in long), 4))
    passed = [r['case'] for r in short if r['ast'] == edits[r['case']] and r['finish']=='stop']
    return dict(long=speed, edit=dict(stats(short),passed=passed))


def report(root, *, control=None, gates=None, dense=None, downs=None, engine=False):
    require((root/'exit').read_text().strip() == '0', 'Restoration incomplete')
    cuda = 'cuda.txt' if engine else 'qualification.txt'
    require('1310d9fe9e24fad639333b6314cef5fee4678a7da1f8aa89049b6544fcf91f46  iq3.cuh'
            in (root/cuda).read_text().splitlines(), 'Unqualified IQ3_S header')
    edits = {t[0]:edit_hash(ref) for t,ref in requests(1,False,True) if ref}
    samples, configs, changed = {'tuned': [],'new': []}, [], []
    for i, mode in enumerate(MODES):
        rows, diff, cfg = arm(root,i,mode,control=control,gates=gates,dense=dense,downs=downs,engine=engine)
        configs.append(cfg)
        changed.append(diff)
        samples[mode].extend(rows)
    mismatch = [a['case'] for a,b in zip(*samples.values(),strict=True) if not parity(a,b)]
    a,b = (aggregate(rows, edits) for rows in samples.values())
    wins = sum(y>x for x,y in zip(a['long']['pairs_tps'],b['long']['pairs_tps']))
    gain = {k:round(100*(b['long'][k]/a['long'][k]-1),3) for k in ('generation_tps','wall_tps')}
    accept = (not mismatch and not any(changed) and min(gain.values()) > 0 and wins >= 2
              and len(b['edit']['passed']) == 3 and b['edit']['wall_s'] <= 1.05*a['edit']['wall_s'])
    return dict(tuned=a, new=b, wins=wins, gain_percent=gain, mismatches=mismatch,
                changed_vs_96=changed, retain_isolated=accept, arms=configs,
                verify=guard(root/'verify.csv'), link=guard(root/'link.csv'))


if __name__ == '__main__':
    print(json.dumps(report(Path(sys.argv[1])), indent=2))
