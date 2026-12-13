"""Replay from public measurements. Private collection requires inspected synthetic replies."""
from collections import Counter
import csv
import json
from pathlib import Path
from statistics import median
import sys
from time import monotonic
from unittest.mock import patch

from chat import clarification as c
from quality.clarify31.cases import BANK, cases
from quality.clarify31.issues import ISSUES, inputs
from quality.direct25 import grade
from quality.direct25.client import digest

OUT=Path('results/2026-12-13/lab-31')


def guard(work):
    if (work/'exit').read_text().strip()!='0':
        raise ValueError('Guard failed')
    with (work/'guard.csv').open() as f:
        rows=list(csv.DictReader(f))
    result=dict(samples=len(rows),max_C=max(float(r['max_C']) for r in rows),
                min_MiB=min(int(r['available_MiB']) for r in rows))
    if result['max_C']>=75 or result['min_MiB']<1200:
        raise ValueError('Guard limit')
    return result


def collect(work):
    health=guard(work)
    rows=[json.loads(s) for s in (work/'rows.jsonl').read_text().splitlines()]
    answers=[json.loads(s) for s in (work/'answers.private').read_text().splitlines()]
    with patch.object(grade,'BANK',BANK), patch.object(grade,'cases',cases), \
         patch.object(grade,'METHODS',{'count','index'}):
        for row,answer in zip(rows,answers,strict=True):
            if digest(answer)!=row['answer_sha256']:
                raise ValueError('Changed reply')
            if row['stage']=='check':
                try:
                    decision='ask' if c.parse(answer)['ask'] else 'clear'
                except ValueError:
                    decision='invalid'
                if row['finish']!='stop' or not row['thought']:
                    decision='invalid'
                if decision!=row['decision']:
                    raise ValueError('Check classification')
                continue
            start=monotonic()
            row.update(grade.new_grade(row['name'],answer,row['finish']=='length'))
            row['grade_s']=round(monotonic()-start,6)
    return dict(health=health,rows=rows)


def group(rows):
    grouped={name:{} for name in ISSUES}
    for row in rows:
        by_stage=grouped[row['name']]
        if row['stage'] in by_stage:
            raise ValueError('Duplicate call')
        by_stage[row['stage']]=row
    for i,(name,stages) in enumerate(grouped.items()):
        question,data,reply=inputs(name)
        msg=c.original(question,data)
        check=stages['check']
        decision=check['decision']
        if decision not in ('ask','clear','invalid'):
            raise ValueError('Unknown decision')
        final=c.confirmed(msg,reply or 'Use the requirements exactly as given.') if decision=='ask' else msg
        expected={'check':msg+'\n\n'+c.INSTRUCTION}
        if decision!='invalid':
            expected['warm']=final
        if decision=='ask':
            expected['cold']=final
        order=list(expected)
        order.insert(0 if i%4 in (0,3) else len(order),'raw')
        expected['raw']=msg
        if list(stages)!=order:
            raise ValueError('Incomplete or reordered workflow')
        for stage,r in stages.items():
            if (r['prompt_sha256']!=digest(expected[stage]) or r['route']!='edits' or
                    r['finish'] not in ('stop','length') or r['wall_s']<=0 or
                    r['cache_n']<0 or (stage!='warm' and r['cache_n'])):
                raise ValueError('Check controls')
            if stage!='check':
                if (r['status']=='pass')!=(r['checks']==['pass']*82 and r['finish']=='stop'):
                    raise ValueError('Inconsistent grade')
    return grouped


def report(data):
    tasks=group(data['rows'])
    def chosen(stage):
        return [stages[stage] for stages in tasks.values() if stage in stages]
    def names(stage,key,want):
        return [r['name'] for r in chosen(stage) if r[key]==want]
    conflicts={n for n,(_,d) in ISSUES.items() if d}
    questions=set(names('check','decision','ask'))
    result=dict(conflicts_asked=sorted(questions & conflicts),missed=sorted(conflicts-questions),
                extra_questions=sorted(questions-conflicts),blocked=names('check','decision','invalid'),
                planning_s=round(sum(r['wall_s'] for r in chosen('check')),3),
                median_check_s=round(median(r['wall_s'] for r in chosen('check')),3))
    for stage in ('raw','warm'):
        rows=chosen(stage)
        all_calls=rows+chosen('check') if stage=='warm' else rows
        solved=set(names(stage,'status','pass'))
        total=sum(r['wall_s']+r.get('grade_s',0) for r in all_calls)
        result[stage]=dict(solved=sorted(solved),conflicts=len(solved & conflicts),
                           clear=len(solved-conflicts),status=dict(Counter(r['status'] for r in rows)),
                           calls=len(all_calls),thought=sum(r['thought'] for r in all_calls),
                           total_s=round(total,3),fixes_per_hour=round(len(solved)*3600/total,2),
                           generation_tps=round(1000*sum(r['predicted_n'] for r in all_calls)/
                                                sum(r['predicted_ms'] for r in all_calls),2))
    raw,warm=(set(result[a]['solved']) for a in ('raw','warm'))
    result.update(gains=sorted(warm-raw),losses=sorted(raw-warm))
    pairs=[(t['warm'],t.get('cold',t['raw'])) for t in tasks.values() if 'warm' in t]
    if pairs:
        result['cache']=dict(pairs=len(pairs),cached_tokens=[a['cache_n'] for a,b in pairs],
                             exact_answers=sum(a['answer_sha256']==b['answer_sha256'] for a,b in pairs),
                             warm_ms=round(sum(a['prompt_ms'] for a,b in pairs),3),
                             cold_ms=round(sum(b['prompt_ms'] for a,b in pairs),3))
    return result


if __name__=='__main__':
    if len(sys.argv)==3 and sys.argv[1]=='--reviewed':
        collected=collect(Path(sys.argv[2]))
        report(collected)
        print(json.dumps(collected,indent=2))
    else:
        print(json.dumps(report(json.loads((OUT/'run.json').read_text())),indent=2))
