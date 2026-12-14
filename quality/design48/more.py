"""Replay verified original tasks without exposing either reference or model answers."""
from pathlib import Path
import json
import sys
from .bench import checked, stage


def bundle(seeds):
    records=json.loads((Path(__file__).parents[1]/'quiz48/observations.json').read_text())
    jobs=[]
    expected={}
    for seed in seeds:
        r,=[x for x in records if x['seed']==seed and x['model']=='Opus 5 Medium']
        if r['status'] in ('excluded','pending') or 'answer' not in r:
            raise ValueError('Only use completed comparisons')
        references = [str(r[k]) for k in ('enumeration','weighted','slice','scan','generated','dynamic') if k in r]
        if len(references) != 2 or len(set(references)) != 1:
            raise ValueError('Need two matching references')
        expected[seed] = references[0]
        requests=[['short',r['prompt'],512]]
        if str(r['answer']).strip()!=expected[seed]:
            requests.append(['long',r['prompt'],2048])
        jobs.append(dict(id=seed,requests=requests))
    return jobs,expected


def run(root,seeds,prepare):
    jobs,expected=bundle(seeds)
    if prepare:
        stage(root,jobs)
        return
    guard,rows,answers=checked(root,jobs)
    for row,answer in zip(rows,answers):
        row.update(correct=row['finish']=='stop' and answer.strip()==expected[row['id']])
    print(json.dumps(dict(rows=rows,guard=guard),indent=2))


if __name__=='__main__':
    run(Path(sys.argv[2]),[int(s) for s in sys.argv[3:]],sys.argv[1]=='prepare')
