"""Bind the paired requests and reviewed grades to the independent fixture manifests."""
from hashlib import sha256
import json
from pathlib import Path
import re

from ga1a_os.ista_session import REPAIR_SHA
from jetson.ista133.report import records
from jetson.ista136.bundle import stage_requests
from quality.ista110.report import require
from quality.ista136 import counts

ROOT = Path(__file__).resolve().parents[2]/'results/2026-12-19/lab-136'


def workstation(root):
    rows = records(root,'workstation')
    job, = stage_requests('workstation')
    for i,(row,model) in enumerate(zip(rows,('ista','ista32'),strict=True)):
        require(row['model']==model and row['name']==job['name']
                and row['prompt_sha256']==job['prompt_sha256']
                and re.fullmatch('[0-9a-f]{64}',row['sha256']) and row['seconds']>0
                and row['samples']>0 and row['min_mib']>=1300 and row['max_c']<75,
                'Invalid workstation receipt')
        row.update(index=i,arm=job['arm'],finish='stop')
    return rows


def measured(root, stage):
    require(stage in ('screen','confirm','trace','fresh'),'Unexpected stage')
    pin,start,*rows,end = records(root,stage)
    require(pin==dict(router=REPAIR_SHA) and start['label']==end['label']==stage
            and start['batch']==512 and start['checkpoints']==2 and end['restores']==0
            and end['samples']>=start['samples']>0 and end['min_mib']>=1300 and end['max_c']<75
            and end['routes']==end['coding']==len(rows)+1 and end['graph_hits']>0
            and end['four_rows'] and end['cuda_mib']==[10359.55,400.71],
            'Check the launch and dispatch')
    for i,(r,j) in enumerate(zip(rows,stage_requests(stage),strict=True)):
        prompt = j.pop('prompt')
        require(all(r[k]==v for k,v in j.items()) and r['index']==i and r['penalty']==0.0
                and r['prompt_sha256']==sha256(prompt.encode()).hexdigest(), 'Different request')
        require(re.fullmatch('[0-9a-f]{64}',r['sha256']) and r['finish'] in ('stop','length')
                and 2048<r['tokens']<=31744 and r['cached']==0 and 0<r['generated']<=1024
                and 0<=r['accepted']<=r['proposed'] and 0<r['gen_ms']<r['seconds']*1000
                and 0<r['prompt_ms']<r['seconds']*1000, 'Check timing and delivery')
    return rows,end


def validate(row, grade, totals):
    require(all(row[k]==grade[k] for k in ('index','name','arm','sha256'))
            and grade['verify_ms']>=0, 'Different answers')
    require(grade['delivery'] in ('cutoff','format','applied')
            and (grade['delivery']=='cutoff')==(row['finish']=='length'), 'Wrong delivery')
    result = grade['result']
    if grade['delivery']!='applied':
        require(result is None, 'Partial edit scored')
        return False
    require(result and grade['verify_ms']>0,'Missing verification')
    for part,n in totals.items():
        item = result[part]
        require(n==item['total'] and 0<=item['passed']<=n
                and (item['status']=='pass')==(item['passed']==n), 'Wrong independent checks')
    solved = all(result[p]['status']=='pass' for p in totals)
    require(result['solved'] is solved,'Inconsistent outcome')
    return solved


def summarize(root, stage):
    rows, end = measured(root,stage)
    grades = json.loads((root/(stage+'-grades.json')).read_text())
    if stage=='fresh':
        from quality.ista136 import fresh
        totals = fresh.counts()
    else:
        totals = counts() | counts(True) if stage=='trace' else counts(stage=='confirm')
    results = {}
    for row,grade in zip(rows,grades,strict=True):
        passed = validate(row,grade,totals[row['name']])
        results.setdefault(row['arm'],[]).append((row,grade,passed))
    summary = {}
    for arm,items in results.items():
        requests_s = sum(r['seconds'] for r,_,_ in items)
        verify_s = sum(g['verify_ms'] for _,g,_ in items)/1000
        solved = [r['name'] for r,_,ok in items if ok]
        tokens = [r['tokens'] for r,_,_ in items]
        summary[arm] = dict(solved=solved, projects=len(items),
            applied=sum(g['delivery']=='applied' for _,g,_ in items),
            cutoffs=sum(g['delivery']=='cutoff' for _,g,_ in items),
            input_range=[min(tokens),max(tokens)], request_s=round(requests_s,3),
            verify_s=round(verify_s,3), fixes_per_hour=round(3600*len(solved)/(requests_s+verify_s),2),
            generation_tps=round(1000*sum(r['generated'] for r,_,_ in items)
                                 /sum(r['gen_ms'] for r,_,_ in items),2))
    summary['guard'] = {k:end[k] for k in ('min_mib','max_c','samples')}
    return summary


def screen(root=ROOT):
    result = summarize(root,'screen')
    old,new = (result[k]['solved'] for k in ('excerpt','full'))
    result['lost'] = [n for n in old if n not in new]
    result['advance'] = len(new)>=3 and not result['lost']
    return result


def replay(root):
    rows = workstation(root)
    label = 'trace' if rows[0]['arm']=='trace' else 'screen'
    cold = next(r for r in measured(root,label)[0] if r['arm']==rows[0]['arm'])
    grades = json.loads((root/'workstation-grades.json').read_text())
    return {r['model']:dict(solved=validate(r,g,counts()[r['name']]),
                            identical=r['sha256']==cold['sha256'], seconds=r['seconds'],
                            min_mib=r['min_mib'],max_c=r['max_c'])
            for r,g in zip(rows,grades,strict=True)}


def revision(root=ROOT):
    a = screen(root)
    require(a['advance'],'Development gate failed')
    b = summarize(root,'confirm')
    first = [a['full'],b['full']]
    c = summarize(root,'trace')
    candidate = c['trace']
    c['lost'] = [n for arm in first for n in arm['solved'] if n not in candidate['solved']]
    c['advance'] = (not c['lost'] and len(candidate['solved'])>=5 and not candidate['cutoffs']
                    and candidate['request_s']<=1.10*sum(arm['request_s'] for arm in first))
    return dict(screen=a,confirm=b,initial_qualified=len(b['full']['solved'])==2,revision=c)


def report(root=ROOT):
    result = revision(root)
    fresh = summarize(root,'fresh') if result['revision']['advance'] else None
    replayed = replay(root)
    return dict(**result,fresh=fresh,workstation=replayed,
                qualified=bool(fresh and len(fresh['trace']['solved'])==2
                               and all(r['solved'] for r in replayed.values())))


if __name__=='__main__':
    print(json.dumps(report(),indent=2))
