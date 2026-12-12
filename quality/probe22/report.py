"""Verify the schedule and grade reviewed synthetic single-line completions on macOS."""
import argparse
from collections import Counter
import csv
from pathlib import Path
import json
from quality.probe22.bank import DEV, TRAIN, TEST
from quality.probe22.driver import GRID
from quality.repair18.score import evaluate, digest
from quality.round19.prepare import read


def telemetry(folder,key):
    if any((folder/f).read_text().strip()!='0' for f in ('exit',f'{key}.exit')):
        raise ValueError('Incomplete experiment')
    with (folder/f'{key}.csv').open() as stream:
        data = list(csv.DictReader(stream))
    high = max(float(x['max_C']) for x in data)
    low = min(int(x['available_MiB']) for x in data)
    if high>=75 or low<1200:
        raise ValueError('Unsafe run')
    return dict(peak_C=high,min_MiB=low)


def grade(task,row,answer):
    if digest(answer)!=row['digest']:
        raise ValueError('Changed answer')
    text = 'return'+answer
    return evaluate(task,dict(row,name=task[0],answer_sha256=digest(text),
                              finish='length' if row['cutoff'] else 'stop'),text)


def collect(folder, starts, tasks):
    result = {}
    for key in starts:
        load,fit,test,*rows = read(folder/f'{key}.jsonl')
        answers = read(folder/f'{key}.private')
        if load['start']!=key or len(rows)!=len(tasks) or len(answers)!=len(rows):
            raise ValueError('Wrong arm or length')
        result[str(key)] = dict(**load,**telemetry(folder,key),**fit,test=test,
                                code=[grade(*args) for args in zip(tasks,rows,answers)])
    return result


def validate(score,count):
    rows = score['rows']
    if (len(rows)!=count or sum(x['correct'] for x in rows)!=score['correct'] or
            any(x['tokens']!=1 or x['wall_s']<=0 or x['loss']<0 for x in rows) or
            round(sum(x['loss'] for x in rows)/count,6)!=score['loss']):
        raise ValueError('Invalid prediction scores')


def summary(records, grids=None, tasks=DEV):
    if grids is None:
        grids = {str(i):GRID if i else [(0,0)] for i in (0,12,16,20)}
    if set(records)!=set(grids):
        raise ValueError('Missing arm')
    baseline = None
    result = {}
    for key,grid in grids.items():
        r = records[key]
        for s in r['fit']:
            validate(s,len(TRAIN))
        validate(r['test'],len(TEST))
        if ([tuple(s['param']) for s in r['fit']]!=grid or r['test']['param']!=r['selected']
                or min(r['fit'],key=lambda x:x['loss'])['param']!=r['selected']):
            raise ValueError('Mismatched calibration')
        rows = r['code']
        if [x['name'] for x in rows]!=[t[0] for t in tasks]:
            raise ValueError('Wrong tasks')
        for x,t in zip(rows,tasks):
            if (not 0<x['tokens']<=64 or x['wall_s']<=0 or
                    x['cutoff']!=(x['status']=='cutoff') or
                    (x['status']=='pass')!=(len(x['checks'])==len(t[4]+t[5]) and set(x['checks'])=={'pass'})):
                raise ValueError('Bad grade')
        wins = {x['name'] for x in rows if x['status']=='pass'}
        if baseline is None:
            baseline = wins
        elapsed = sum(x['wall_s']+x['grade_s'] for x in rows)
        result[key] = dict(selected=r['selected'],training_loss=[x['loss'] for x in r['fit']],
                           digits=r['test']['correct'],digit_loss=r['test']['loss'],
                           solved=len(wins),gained=sorted(wins-baseline),lost=sorted(baseline-wins),
                           status=dict(Counter(x['status'] for x in rows)),
                           code_s=round(elapsed,3),solves_hour=round(3600*len(wins)/elapsed,2),
                           load_s=r['load_s'],peak_C=r['peak_C'],min_MiB=r['min_MiB'])
    return result


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('records',type=Path)
    parser.add_argument('--reviewed',type=Path)
    args = parser.parse_args()
    if args.reviewed:
        data = collect(args.reviewed,(0,12,16,20),DEV)
        with args.records.open('x') as out:
            print(json.dumps(data,indent=2),file=out)
    print(json.dumps(summary(json.loads(args.records.read_text())),indent=2))
