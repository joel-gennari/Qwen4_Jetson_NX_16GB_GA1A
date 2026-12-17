"""Check paired measurements, then grade reviewed private answers on the Mac only."""
import argparse
import csv
from hashlib import sha256
import json
import math
from pathlib import Path

from jetson.ista96.bundle import schedule
from jetson.ista96.repairs import CASES
from jetson.ista96.trial import SMOKE
from jetson.speed71.report import rate
from jetson.stock73.report import edit_hash, requests
from quality.repair62.evaluate import check

ARMS = ('control', 'tuned', 'tuned', 'control', 'control', 'tuned')


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def read(root, index, mode, tasks):
    require((root/f'{index}.exit').read_text().strip() == '0', 'Arm incomplete')
    cfg = json.loads((root/f'{index}.json').read_text())
    require(cfg['mode'] == mode, 'Wrong arm')
    tuned = mode in ('control', 'tuned')
    require(cfg['dispatch'] == (['s mode=4', 'xs mode=4', 'xxs mode=5'] if tuned else []),
            'Unexpected CUDA dispatch')
    require(('dot-experiment/down72/full/candidate.so' in cfg['loaded']) == tuned,
            'Wrong CUDA library')
    rows = list(map(json.loads, (root/f'{index}.jsonl').read_text().splitlines()))
    for r, task in zip(rows, [SMOKE]+tasks, strict=True):
        t = r['timings']
        require(r['case'] == task[0] and r['index'] == index and not t['cache_n']
                and r['prompt_sha256'] == sha256(task[1].encode()).hexdigest()
                and t['prompt_n'] + task[2] <= cfg['context']
                and r['finish'] in ('stop', 'length') and 0 < t['predicted_n'] <= task[2]
                and 0 < t['predicted_ms'] <= r['total_s']*1000
                and math.isfinite(r['total_s']), 'Bad accounting')
    require(rows[0]['correct'] and rows[0]['finish'] == 'stop', 'Smoke failed')
    log = list(csv.DictReader((root/f'{index}.csv').read_text().splitlines()))
    low = min(int(r['available_MiB']) for r in log)
    peak = max(float(r['max_C']) for r in log)
    require(low >= 1200 and 0 < peak < 75, 'Outside guard')
    return rows[1:], dict(cfg, min_MiB=low, max_C=peak)


def stats(rows):
    data = {r['case']: r for r in rows}
    require(len(data) == len(rows), 'Duplicate task')
    return dict(rate(data, data), cutoffs=[r['case'] for r in rows if r['finish']=='length'],
                proposed=sum(r['timings'].get('draft_n', 0) for r in rows),
                accepted=sum(r['timings'].get('draft_n_accepted', 0) for r in rows))


def screen(root, depth=False):
    require((root/'exit').read_text().strip() == '0', 'Incomplete screen')
    results = []
    probes = schedule()['probes']
    previous = None
    settings = set()
    for i, mode in enumerate(('tuned','tuned') if depth else ('stock','plain','tuned')):
        rows, cfg = read(root, i, mode, probes)
        settings.add((cfg['context'], cfg['batch']))
        require(len(settings) == 1 and cfg['draft'] == (None if mode == 'stock' else 'Q8_0'),
                'Unmatched settings')
        require(cfg['depth'] == ((4, 3) if depth else (0, 4, 4))[i]
                and cfg['block'] == -1, 'Bad probe configuration')
        require(all(r['route']==('stock' if mode=='stock' else 'coding')
                    and r['timings']['predicted_n']==192 for r in rows), 'Bad probe')
        if previous is not None and mode == 'tuned' and not depth:
            for a, b in zip(previous, rows, strict=True):
                require(a['sha256']==b['sha256'] and a['finish']==b['finish'] and
                        all(a['timings'][k]==b['timings'][k] for k in
                            ('prompt_n','predicted_n','draft_n','draft_n_accepted')), 'CUDA mismatch')
        previous = rows
        results.append(dict(stats(rows), mode=mode, depth=cfg['depth'], dispatch=cfg['dispatch'],
                            min_MiB=cfg['min_MiB'], max_C=cfg['max_C'],
                            individual_tps=[stats([r])['generation_tps'] for r in rows]))
    return results


def report(root, reviewed=False):
    require((root/'exit').read_text().strip() == '0', 'Trial incomplete')
    blocks = schedule()['blocks']
    edits = {t[0]: edit_hash(ref) for t, ref in requests(1, False, True) if ref}
    arms = {'control': [], 'tuned': []}
    settings = set()
    answers = {}
    config = []
    for i, mode in enumerate(ARMS):
        rows, cfg = read(root, i, mode, blocks[i//2])
        settings.add((cfg['context'], cfg['batch'], cfg['depth'], cfg['draft']))
        require(cfg['block']==i//2 and len(settings)==1, 'Mismatched settings')
        require([r['kind'] for r in rows] == ['long','long','edit']+['repair']*4, 'Bad schedule')
        for r in rows:
            require(r['route'] == ('edits' if r['kind'] in ('edit','repair') else 'coding'), 'Route changed')
        config.append(cfg)
        arms[mode].extend(rows)
        if reviewed:
            lines = (root/f'{i}.private').read_text().splitlines()
            for r, (name, text) in zip(rows[3:], map(json.loads, lines), strict=True):
                require(r['case']==name and sha256(text.encode()).hexdigest()==r['sha256'], 'Changed answer')
                answers[mode, name] = dict(answer=text, finish=r['finish'])
    for a, b in zip(*arms.values(), strict=True):
        require(a['timings']['prompt_n']==b['timings']['prompt_n'], 'Unequal input')
    summary = {}
    for mode, rows in arms.items():
        arm = summary[mode] = {}
        for kind in ('long', 'edit', 'repair'):
            subset = [r for r in rows if r['kind']==kind]
            arm[kind] = stats(subset)
            if kind == 'long':
                arm[kind]['pairs_tps'] = [stats(subset[i:i+2])['generation_tps'] for i in (0,2,4)]
                arm[kind]['unparsed'] = [r['case'] for r in subset if not r['ast']]
                depth = config[0]['depth']
                samples = [r['timings'] for r in subset]
                if all(t.get('draft_n') and t['draft_n'] == depth * (
                        t['predicted_n'] - 1 - t['draft_n_accepted']) for t in samples):
                    passes = arm[kind]['proposed'] // depth
                    arm[kind].update(passes=passes, ms_per_pass=round(
                        sum(t['predicted_ms'] for t in samples) / passes, 3))
            if kind == 'edit':
                arm[kind]['passed'] = [r['case'] for r in subset
                                       if r['finish']=='stop' and r['ast']==edits[r['case']]]
        arm['min_MiB'] = min(c['min_MiB'] for c in config if c['mode']==mode)
        arm['max_C'] = max(c['max_C'] for c in config if c['mode']==mode)
        if reviewed:
            grades = {c.name: check(c, answers[mode,c.name], islower_check=True) for c in CASES}
            arm['grades'] = grades
            solves = sum(v['solved'] for v in grades.values())
            elapsed = arm['repair']['wall_s'] + sum(v.get('grading_seconds',0) for v in grades.values())
            arm['repair'].update(solved=solves, verified_per_hour=round(solves*3600/elapsed, 2))
    return summary


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('root', type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--reviewed', action='store_true')
    mode.add_argument('--screen', choices=('first', 'depth'))
    args = parser.parse_args()
    result = screen(args.root, args.screen == 'depth') if args.screen else report(args.root, args.reviewed)
    print(json.dumps(result, indent=2))
