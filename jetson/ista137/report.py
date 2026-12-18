"""Reconcile frozen inputs, private answer hashes, retry eligibility and checks."""
from collections import Counter
import json
from pathlib import Path
import re

from ga1a_os.ista_session import REPAIR_SHA
from jetson.ista133.report import records
from jetson.ista136.report import validate
from jetson.ista137 import bundle
from quality.ista110.report import require

ROOT = Path(__file__).resolve().parents[2]/'results/2026-12-19/lab-137'


def measured(root,stage):
    stage = {'grid':'first','component':'challenge'}.get(stage,stage)
    pin,start,*rows,end = records(root,stage)
    require(pin==dict(router=REPAIR_SHA) and start['label']==end['label']==stage
            and start['batch']==512 and start['checkpoints']==2 and end['restores']==0
            and end['samples']>=start['samples']>0 and end['min_mib']>=1300 and end['max_c']<75
            and end['routes']==end['coding']==len(rows)+1 and end['graph_hits']>0
            and end['four_rows'] and end['cuda_mib']==[10359.55,400.71], 'Check dispatch and guard')
    for i,r in enumerate(rows):
        require(r['index']==i and r['penalty']==0.0 and r['finish'] in ('stop','length')
                and 2048<r['tokens']<=31744 and r['cached']==0 and 0<r['generated']<=1024
                and 0<=r['accepted']<=r['proposed'] and 0<r['gen_ms']<r['seconds']*1000
                and 0<r['prompt_ms']<r['seconds']*1000, 'Check timing and delivery')
        for key in ('sha256','prompt_sha256','prior_sha256','feedback_sha256'):
            if stage in ('first','challenge') and key in ('prior_sha256','feedback_sha256'):
                require(r[key]=='','Unexpected previous answer')
            else:
                require(re.fullmatch('[0-9a-f]{64}',r[key]),'Invalid hash')
    return rows,{k:end[k] for k in ('min_mib','max_c','samples')}


def checked(root,stage):
    rows,guard = measured(root,'final' if stage=='recheck' else stage)
    grades = json.loads((root/(stage+'-grades.json')).read_text())
    if stage=='diagnostic':
        from quality import ista136
        from quality.ista136 import fresh
        totals = ista136.counts() | fresh.counts()
    elif stage in ('challenge','final','component','focused','recheck','rebuild'):
        from quality.ista137 import challenge
        totals = challenge.counts()
    else:
        from quality import ista137
        totals = ista137.counts() | ista137.counts(True)
    pairs = {}
    for row,g in zip(rows,grades,strict=True):
        name = row['name']
        normalized = dict(g,delivery='format') if g['delivery']=='syntax' else g
        validate(row,normalized,totals[name])
        require(g['grade_ms']>=0,'Invalid grading time')
        visible = g['visible']
        if g['delivery']=='applied' and stage!='diagnostic':
            limit = 6
            if stage in ('grid','repair','challenge','final'):
                from quality.ista137.expanded import manifest
                limit = manifest(stage in ('challenge','final'))[name]['total']
            if stage in ('component','focused','recheck','rebuild'):
                from quality.ista137.expanded import grid
                examples = grid(challenge.verified()[name],challenge.EXTRA[name])
                limit = len(examples)+len({json.dumps(args[0]) for args,_ in examples})
            require(visible and visible['total']==limit and 0<=visible['passed']<=limit
                    and bool(g['issue_sha256'])==(visible['passed']!=limit),'Visible verification missing')
        else:
            require(visible is None and bool(g['issue_sha256'])==(g['delivery']!='applied'),'Bad rejection')
        key = name,row['arm']
        require(key not in pairs,'Duplicate request')
        pairs[key] = row,g
    return pairs,guard


def passed(grade):
    return bool(grade['result'] and grade['result']['solved'])


def diagnostic(root=ROOT):
    pairs,guard = checked(root,'diagnostic')
    require(list(pairs)==[('courier','retry'),('ferry','blind'),('ferry','retry')],'Wrong regressions')
    for (name,arm),(row,grade) in pairs.items():
        label,index = ('trace',3) if name=='courier' else ('fresh',1)
        first = json.loads((bundle.PRIOR/(label+'-grades.json')).read_text())[index]
        message = bundle.FORMAT if name=='courier' else bundle.BLIND if arm=='blind' else bundle.FERRY
        require(row['prior_sha256']==first['sha256'] and row['feedback_sha256']==bundle.digest(message),
                'Previous failure or feedback changed')
    return dict(guard=guard,results=[dict(name=n,arm=a,solved=passed(g),seconds=r['seconds'],
                                         delivery=g['delivery']) for (n,a),(r,g) in pairs.items()])


def summarize(first,retries,names,arm):
    attempts,solved,withheld,false_passes = [],[],[],[]
    for name in names:
        row,grade = first[name,'first']
        attempts.append((row,grade))
        if arm!='first' and grade['issue_sha256']:
            # A malformed proposal has only the common regeneration attempt.
            key = (name,arm if grade['delivery']=='applied' else 'retry')
            row,grade = retries[key]
            attempts.append((row,grade))
        if arm!='first' and grade['issue_sha256']:
            withheld.append(name)
        elif passed(grade):
            solved.append(name)
        elif not grade['issue_sha256']:
            false_passes.append(name)
    request_s = sum(r['seconds'] for r,_ in attempts)
    verify_s = sum(g['verify_ms'] for _,g in attempts)/1000
    hidden_s = sum(g['grade_ms'] for _,g in attempts)/1000
    time_s = request_s+verify_s+hidden_s
    return dict(solved=solved,projects=len(names),requests=len(attempts),
                delivery=dict(Counter(g['delivery'] for _,g in attempts)),
                withheld=withheld,visible_pass_hidden_failure=false_passes,
                request_s=round(request_s,3),verification_s=round(verify_s,3),
                hidden_scoring_s=round(hidden_s,3),total_s=round(time_s,3),
                fixes_per_hour=round(len(solved)*3600/time_s,2),
                generation_tps=round(1000*sum(r['generated'] for r,_ in attempts)
                                     /sum(r['gen_ms'] for r,_ in attempts),2))


def comparison(root,stage,repeat):
    from quality import ista137
    first,guard = checked(root,stage)
    expected = []
    for (key,(row,g)),job in zip(first.items(),bundle.requests(stage),strict=True):
        require(key==(job['name'],'first') and row['prompt_sha256']==job['prompt_sha256'],'First input changed')
        if g['issue_sha256']:
            expected.append((row['name'],'retry'))
            if g['delivery']=='applied':
                expected.append((row['name'],'blind'))
    retries,guard2 = checked(root,repeat) if expected else ({},None)
    require(set(retries)==set(expected),'Retry plan disagrees with visible checks')
    for (name,arm),(r,g) in retries.items():
        prior,old = first[name,'first']
        feedback_hash = old['issue_sha256'] if arm=='retry' else bundle.digest(bundle.BLIND)
        require(r['prior_sha256']==prior['sha256'] and r['feedback_sha256']==feedback_hash,
                'Unmatched retry evidence')
    result = dict(first_guard=guard,retry_guard=guard2)
    labels = [('combined',[k[0] for k in first])]
    if stage=='first':
        labels += [('development',list(ista137.counts())),('held',list(ista137.counts(True)))]
    for title,names in labels:
        groups = {a:summarize(first,retries,names,a) for a in ('first','blind','retry')}
        before,after = (groups[k]['solved'] for k in ('first','retry'))
        groups['lost'] = [n for n in before if n not in after]
        groups['gained'] = [n for n in after if n not in before]
        result[title] = groups
    return result


def components(root):
    original,_ = checked(root,'challenge')
    first,_ = checked(root,'component')
    repeated,_ = checked(root,'recheck')
    new,guard = checked(root,'focused')
    combined = {}
    require(original.keys()==first.keys(),'Component inputs changed')
    changed = set()
    for (name,arm),(row,grade) in first.items():
        prior = original[name,arm][1]
        require(prior['result']==grade['result'],'Different first hidden grades')
        if not grade['issue_sha256']:
            continue
        key = name,'retry'
        if grade['issue_sha256']==prior['issue_sha256']:
            combined[key] = repeated[key]
        else:
            changed.add(key)
            combined[key] = new[key]
        retry = combined[key][0]
        require(retry['prior_sha256']==row['sha256'] and retry['feedback_sha256']==grade['issue_sha256'],
                'Mismatch in component corrections')
    require(set(new)==changed,'Unexpected component requests')
    names = [k[0] for k in first]
    return dict(guard=guard,changed_feedback=sorted(k[0] for k in changed),
                initial=summarize(first,combined,names,'first'),
                corrected=summarize(first,combined,names,'retry'))


def reconstruction(root):
    first,_ = checked(root,'component')
    revised,guard = checked(root,'rebuild')
    jobs = bundle.bank('rebuild')
    require(list(revised)==[(j['name'],'retry') for j in jobs],'Missing reconstruction')
    for job in jobs:
        key = job['name']
        before,grade = first[key,'first']
        row,_ = revised[key,'retry']
        require(row['prior_sha256']==before['sha256'] and row['feedback_sha256']==grade['issue_sha256']
                and row['target'] in job['targets'],'Wrong target or previous answer')
    return dict(guard=guard,corrected=summarize(first,revised,[j['name'] for j in jobs],'retry'))


def report(root=ROOT):
    from quality.ista137 import expanded
    for fresh in (False,True):
        require(expanded.freeze(fresh)==expanded.manifest(fresh),'Changed verification bank')
    small = comparison(root,'first','retry')
    grid = comparison(root,'grid','repair')
    challenge = comparison(root,'challenge','final')
    require(small['combined']['first']['solved']==grid['combined']['first']['solved'],
            'Original grades must agree across visible sets')
    quality = bool(challenge['combined']['gained'] and not challenge['combined']['lost']
                   and not grid['combined']['lost'])
    return dict(diagnostic=diagnostic(root),curated=small,expanded=grid,
                unseen=challenge,expanded_met_quality_gate=quality,component_diagnostic=components(root),
                reconstruction=reconstruction(root))


if __name__=='__main__':
    print(json.dumps(report(),indent=2))
