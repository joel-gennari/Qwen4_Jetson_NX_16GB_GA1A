"""Score reviewed looped answers or replay their saved grades."""
import argparse
import csv
import json
from pathlib import Path

from quality.budget21 import depth, workflow as w
from quality.round19 import evaluate as e, prepare as p


def grade(private, controls):
    if (private/'exit').read_text().strip()!='0':
        raise ValueError('Trial failed')
    for pair in depth.ORDER:
        if (private/(pair+'.exit')).read_text().strip()!='0':
            raise ValueError('Incomplete pair')
        block, passes = map(int,pair)
        row, = p.read(private/(pair+'.jsonl'))
        answer, = p.read(private/(pair+'.private'))
        ref = controls[block]
        if (row['name']!=ref['name'] or row['prompt_sha256']!=ref['prompt_sha256']
                or row['passes']!=passes or row['block']!=block):
            raise ValueError('Changed request')
        with (private/(pair+'.csv')).open() as f:
            samples = list(csv.DictReader(f))
        row.update(part=ref['part'],arm='rewrite',load_s=int((private/(pair+'.load')).read_text()),
                   peak_C=max(float(r['max_C']) for r in samples),
                   min_MiB=min(int(r['available_MiB']) for r in samples))
        yield e.assess('projects',w.BANK[row['name']],row,answer)[0]


def summary(rows,controls):
    if len(rows)!=len(depth.ORDER) or len(controls)!=3:
        raise ValueError('Incomplete bank')
    for pair,r in zip(depth.ORDER,rows):
        block,passes = map(int,pair)
        control = controls[block]
        if (r['passes']!=passes or r['block']!=block or r['cached'] or not r['observed']
                or r['finish'] not in ('length','stop') or not 0<r['wall_s']<=90
                or r['load_s']<0 or r['peak_C']>=75 or r['min_MiB']<1200
                or not 0<=r['answer_tokens']<=r['tokens']<=1536
                or any(r[k]!=control[k] for k in ('part','name','prompt_sha256','prompt_tokens'))):
            raise ValueError('Loop control mismatch')
        w.report.validate(w.BANK[r['name']],r,True)
    result = {}
    for passes in (1,3):
        group = [r for r in rows if r['passes']==passes]
        solve = [w.BANK[r['name']][2+r['part']][0] for r in group if w.report.solved(r)]
        elapsed = sum(r['wall_s']+r['grade_s'] for r in group)
        load = sum(r['load_s'] for r in group)
        tokens = sum(r['tokens'] for r in group)
        answer = sum(r['answer_tokens'] for r in group)
        result[str(passes)] = dict(solved=solve,tokens=tokens,answer_tokens=answer,
                                  estimated_other=tokens-answer,cutoffs=sum(r['finish']=='length' for r in group),
                                  tokens_s=round(1000*tokens/sum(r['generation_ms'] for r in group),2),
                                  requests_and_grading_s=round(elapsed,3),load_s=load,
                                  fixes_hour_with_load=round(3600*len(solve)/(elapsed+load),2))
    return result


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reviewed',type=Path)
    parser.add_argument('--out',type=Path,default=Path('results/2026-12-13/lab-21'))
    args = parser.parse_args()
    controls = [r for r in p.read(args.out/'next.jsonl') if r['budget']==512]
    path = args.out/'depth.jsonl'
    if args.reviewed:
        rows = list(grade(args.reviewed,controls))
        summary(rows,controls)
        e.save(path,rows)
    print(json.dumps(summary(p.read(path),controls),indent=2))
