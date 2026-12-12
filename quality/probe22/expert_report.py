"""Verify coordinate calibration and the rotating expert-only comparison."""
import argparse
import json
from pathlib import Path
from quality.probe22.recurrent import TASKS
from quality.probe22.report import grade, telemetry, validate, summary, read

LAYERS = (21,23,25,27)


def collect(folder):
    load, fit, test, *rows = read(folder/'0.jsonl')
    answers = read(folder/'0.private')
    if len(rows)!=len(answers) or load['start']!=0:
        raise ValueError('Invalid run')
    code = [grade(TASKS[r['index']],r,text) for r,text in zip(rows,answers)]
    return dict(**load,**telemetry(folder,0),**fit,test=test,code=code)


def summarize(data):
    base, fixed = data['controls']
    if (base['param']!=['0,0,0,0',0] or fixed['param']!=['0,0,0,0',0.25] or
            len(data['fit'])!=8 or len(data['test'])!=3):
        raise ValueError('Invalid controls')
    best = fixed
    for i in range(4):
        trials = data['fit'][2*i:2*i+2]
        for trial,step in zip(trials,('-0.5','0.5')):
            validate(trial,8)
            vector = best['param'][0].split(',')
            vector[i] = step
            if trial['param']!=[','.join(vector),0.25]:
                raise ValueError('Wrong coordinate')
        best = min([best]+trials,key=lambda t:t['loss'])
    if data['arms']!=[x['param'] for x in (base,fixed,best)]:
        raise ValueError('Wrong minimizer')
    order = [(i,(i+j)%3) for i in range(len(TASKS)) for j in range(3)]
    if [(x['index'],x['arm']) for x in data['code']]!=order:
        raise ValueError('Unmatched tasks')
    grids,records = {},{}
    for k,(key,fit) in enumerate(zip(('base','fixed','trained'),(base,fixed,best))):
        grids[key] = [tuple(fit['param'])]
        records[key] = dict(fit=[fit],selected=fit['param'],test=data['test'][k],
                            code=[x for x in data['code'] if x['arm']==k],
                            load_s=data['load_s'],peak_C=data['peak_C'],min_MiB=data['min_MiB'])
    result = summary(records,grids,TASKS)
    result['fit_s'] = round(sum(x['wall_s'] for t in [fixed]+data['fit'] for x in t['rows']),3)
    return result


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('records',type=Path)
    parser.add_argument('--reviewed',type=Path)
    args = parser.parse_args()
    if args.reviewed:
        data = collect(args.reviewed)
        with args.records.open('x') as out:
            print(json.dumps(data,indent=2),file=out)
    print(json.dumps(summarize(json.loads(args.records.read_text())),indent=2))
