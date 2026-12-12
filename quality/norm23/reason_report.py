"""Grade reviewed corrections, or replay only the aggregate records."""
import argparse
import json
from pathlib import Path
from quality.norm23.reason import MODES
from quality.probe22.report import telemetry
from quality.round19 import evaluate as e, prepare as p, report
from quality.search23.evaluate import BANK


def collect(folder,controls):
    for mode in MODES:
        name = str(mode)
        stats = telemetry(folder,name)
        load = int((folder/(name+'.load')).read_text())
        rows = []
        for row,answer in zip(p.read(folder/(name+'.jsonl')),p.read(folder/(name+'.private')),strict=True):
            ref = next(c for c in controls if c['name']==row['name'])
            row.update(part=ref['part'],arm='rewrite')
            rows.append(e.assess('projects',BANK[row['name']],row,answer)[0])
        yield dict(mode=mode,load_s=load,rows=rows,**stats)


def summary(records,controls):
    if [d['mode'] for d in records]!=list(MODES) or len(controls)!=3:
        raise ValueError('Missing mode or controls')
    result = {}
    for i,d in enumerate(records):
        if d['load_s']<0 or d['peak_C']>=75 or d['min_MiB']<1200:
            raise ValueError('Invalid telemetry')
        mode = d['mode']
        rows = d['rows']
        for r,c in zip(rows,controls[i:]+controls[:i],strict=True):
            if (r['mode']!=mode or r['cached'] or not r['observed'] or r['finish'] not in ('length','stop')
                    or not 0<r['tokens']<=1536 or not 0<r['wall_s']<=240 or c['budget']!=512
                    or any(r[k]!=c[k] for k in ('name','part','prompt_sha256'))):
                raise ValueError('Changed repair')
            report.validate(BANK[r['name']],r,True)
        wins = sorted(r['name'] for r in rows if report.solved(r))
        elapsed = sum(r['wall_s']+r['grade_s'] for r in rows)
        result[mode] = dict(solved=wins,tokens=sum(r['tokens'] for r in rows),
                            cutoffs=sum(r['finish']=='length' for r in rows),
                            request_grade_s=round(elapsed,3),load_s=d['load_s'])
    return result


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out',type=Path)
    parser.add_argument('--reviewed',type=Path)
    args = parser.parse_args()
    controls = p.read(args.out/'search/next.jsonl')[-3:]
    path = args.out/'reason.jsonl'
    if args.reviewed:
        data = list(collect(args.reviewed,controls))
        summary(data,controls)
        e.save(path,data)
    print(json.dumps(summary(p.read(path),controls),indent=2))
