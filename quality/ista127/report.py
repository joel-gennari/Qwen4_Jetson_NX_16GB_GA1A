"""Count all completed requests and separate counter coverage from answer delivery."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from jetson.ista99.report import guard, require
from quality.ista126.report import RESULTS, compare
from quality.ista127.bundle import tasks

CONTROL = RESULTS/'2026-12-18/lab-126/parity'


def stats(rows):
    def total(key):
        return sum(r[key] for r in rows)
    n, a, tokens = total('proposed'), total('accepted'), total('generated')
    seconds = total('generation_ms')/1000
    return dict(proposed=n,accepted=a,accept_pct=round(100*a/n,3),
                tokens=tokens, tokens_per_pass=round(1+4*a/n,4),
                generation_s=round(seconds,5),wall_s=round(total('seconds'),5),
                generation_tps=round(tokens/seconds,4),wall_tps=round(tokens/total('seconds'),4),
                ms_per_pass=round(4000*seconds/n,3),
                cutoffs=[r['name'] for r in rows if r['finish']!='stop'])


def phases(rows):
    missing = [r for r in rows if r['phases'] is None]
    result = dict(excluded=[r['name'] for r in missing],
                  excluded_proposals=sum(r['proposed'] for r in missing),
                  excluded_accepted=sum(r['accepted'] for r in missing))
    rows = [r for r in rows if r['phases'] is not None]
    for r in rows:
        p = r['phases']
        require(set(p)=={'answer','reason','unknown'} and all(len(v)==5 and
                all(type(x) is int and x>=0 for x in v) for v in p.values()),'Invalid histogram')
        require(sum(sum(v) for v in p.values())*4==r['proposed'] and
                sum(i*n for v in p.values() for i,n in enumerate(v))==r['accepted'],'Unmatched steps')
    for key in ('reason','answer','unknown'):
        counts = [sum(r['phases'][key][i] for r in rows) for i in range(5)]
        n = sum(counts)
        a = sum(i*c for i,c in enumerate(counts))
        result[key] = dict(steps=n,accepted=a,accept_pct=round(25*a/n,3) if n else None,
                           histogram=counts, reached=[sum(counts[i:]) for i in range(1,5)])
        if n:
            # Censor after position three, holding the first three matches fixed.
            # A fifth proposal can only pay when all four already matched.
            result[key]['depth3_required_cost_drop_pct'] = round(100*counts[4]/(n+a),3)
            result[key]['depth5_max_cost_rise_pct'] = round(100*counts[4]/(n+a),3)
    require(sum(result[k]['steps'] for k in ('reason','answer','unknown'))*4 ==
            sum(r['proposed'] for r in rows),'Invalid totals')
    return result


def report(root):
    require(all((root/f).read_text().strip()=='0' for f in ('exit','1.exit')), 'Incomplete run')
    cfg = json.loads((root/'1.json').read_text())
    startup = cfg.pop('startup_s')
    expected = json.loads((CONTROL/'1.json').read_text())
    del expected['startup_s']
    require(cfg==expected and 0<startup<181,'Unexpected dispatch')
    rows = list(map(json.loads,(root/'1.jsonl').read_text().splitlines()))
    original = list(map(json.loads,(CONTROL/'1.jsonl').read_text().splitlines()))
    arms = {0:[],512:[]}
    for job,row in zip(tasks(),rows[2:],strict=True):
        require(all(row[k]==v for k,v in job.items() if k!='prompt') and
                sha256(job['prompt'].encode()).hexdigest()==row['prompt_sha256'] and
                row['thought']==bool(job['budget']) and row['route']=='coding' and not row['cache']
                and row['finish'] in ('stop','length') and 0<row['generated']<=row['limit']
                and 0<row['input']<=2048-row['limit'] and 0<row['generation_ms']<=1000*row['seconds']
                and 0<=row['accepted']<=row['proposed'] and row['proposed']%4==0 and row['proposed']>0,
                'Bad request')
        arms[job['budget']].append(row)
    off, thinking = arms.values()
    clean = [{k:v for k,v in r.items() if k!='phases'} for r in thinking]
    parity = compare(rows[:2]+clean)
    for a,b,c in zip(off,thinking,original[2:],strict=True):
        require(a['input']==b['input']+1 and all(b[k]==c[k] for k in ('proposed','accepted')),
                'Unexpected template or thinking draft totals')
    return dict(verify=guard(root/'verify.csv'),guard=guard(root/'1.csv'),startup_s=startup,
                matched_thinking=parity['matched'],previous_solves=parity['previous_solves'],
                off=stats(off),thinking=stats(thinking),
                thinking_lower=sum(b['accepted']*a['proposed']<a['accepted']*b['proposed']
                                   for a,b in zip(off,thinking)),
                off_phases=phases(off),thinking_phases=phases(thinking))


if __name__=='__main__':
    print(json.dumps(report(Path(sys.argv[1])),indent=2))
