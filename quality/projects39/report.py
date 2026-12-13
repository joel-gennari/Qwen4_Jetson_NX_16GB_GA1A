"""Grade inert JSON in private and replay sanitized project measurements."""
from collections import Counter
import json
from pathlib import Path
import sys

from chat import answer_check, clarification
from quality.projects39.keys import expected, TASKS
from quality.stock35.report import SECTIONS, digest, inspect_run, verify_plan

OUT = Path('results/2026-12-13/lab-39')
MODES = ('stock', 'boost', 'checked', 'review')


def score(i, answer, finish):
    if finish != 'stop':
        return 'cutoff'
    def unique(pairs):
        if len(dict(pairs)) != len(pairs):
            raise ValueError('Repeated file')
        return dict(pairs)
    try:
        patch = json.loads(answer, object_pairs_hook=unique)
    except (ValueError, RecursionError):
        return 'format'
    if not isinstance(patch,dict) or any(type(value)!=int for value in patch.values()):
        return 'format'
    target = expected(i)
    if patch.keys()!=target.keys():
        return 'files'
    return 'pass' if patch==target else 'values'


def problem(i, decision):
    _, text, detail = TASKS[i]
    if decision['decision']=='ask':
        return clarification.confirmed(text,detail or 'Use the requirements exactly as given.')
    return text


def batches():
    for tag in SECTIONS:
        engine = tag.rstrip('012')
        for block in map(int,tag[len(engine):]):
            yield engine,block


def collect(root):
    data = dict(guards=inspect_run(root), rows=[])
    indices = {name:i for i,(name,*_) in enumerate(TASKS)}
    for engine,block in batches():
        stem = root/f'{engine}{block}'
        rows = list(map(json.loads,stem.with_suffix('.jsonl').read_text().splitlines()))
        answers = map(json.loads,stem.with_suffix('.private').read_text().splitlines())
        decisions = {r['name']:r for r in rows if r['stage']=='decision'}
        for r,answer in zip((r for r in rows if r['stage']!='decision'),answers,strict=True):
            i = indices[r['name']]
            if (r['engine'],r['block'],r['answer_sha256'])!=(engine,block,digest(answer)):
                raise ValueError('Reply or run mismatch')
            if r['stage']=='check':
                verify_plan(TASKS[i][1],answer,r,decisions[r['name']])
            else:
                r['grade'] = score(i,answer,r['finish'])
                if r['stage']=='checked' and answer.strip():
                    prompt = problem(i,decisions[r['name']])
                    r['review_hash'] = digest(answer_check.prompt(prompt,answer))
        data['rows'].extend(rows)
    return data


def validate(data):
    groups = {}
    rows = iter(data['rows'])
    for engine,block in batches():
        for i in range(7*block,min(7*block+7,len(TASKS))):
            name,text,_ = TASKS[i]
            group = groups[engine,i] = {}
            def take(stage, prompt=None):
                row = next(rows,None)
                if not row or (row['name'],row['stage'])!=(name,stage):
                    raise ValueError('Incomplete or out-of-order record')
                group[stage] = row
                if stage=='decision':
                    if (row['decision'] not in ('ask','clear','invalid') or row['delay_s']<0 or
                            (row['decision']!='ask' and row.get('provisional'))):
                        raise ValueError('Decision')
                    return row
                if (row['block']!=block or row['engine']!=engine or
                        (prompt and prompt!=row['prompt_sha256']) or
                        len(row['routes'])!=int(engine=='boost') or (engine=='stock' and row['draft_n'])):
                    raise ValueError('Mismatched pair')
                if (row['predicted_ms']<=0 or row['wall_s']<=0 or (stage!='checked' and row['cache_n']) or
                        row['finish'] not in ('length','stop') or (stage=='raw' and not row['thought'])):
                    raise ValueError('Invalid telemetry')
                if stage!='check' and (row['grade'] not in ('pass','values','files','format','cutoff') or
                                       (row['finish']=='length')!=(row['grade']=='cutoff')):
                    raise ValueError('Invalid grade')
                return row
            take('raw',digest(text))
            if engine=='boost':
                take('check')
                decision = take('decision')
                if decision['decision']!='invalid':
                    answer = take('checked',digest(problem(i,decision)))
                    if 'review_hash' in answer:
                        take('review',answer['review_hash'])
    if next(rows,None) is not None:
        raise ValueError('Extra rows')
    return groups


def summary(data):
    groups = validate(data)
    def measurement(i, mode):
        g = groups['stock' if mode=='stock' else 'boost',i]
        if mode in ('stock','boost'):
            return g['raw']['grade'], [g['raw']], 0
        stages = ['check','checked'] + (['review'] if mode=='review' else [])
        calls = [g[key] for key in stages if key in g]
        return calls[-1].get('grade','blocked'),calls,g['decision']['delay_s']
    def metrics(indices, mode):
        measurements = [measurement(i,mode) for i in indices]
        grades = Counter(m[0] for m in measurements)
        calls = [r for _,rows,_ in measurements for r in rows]
        n = sum(r['predicted_n'] for r in calls)
        duration = sum(r['wall_s'] for r in calls)+sum(m[2] for m in measurements)
        return dict(solved=grades['pass'],exact_files=grades['pass']+grades['values'],grades=grades,
                    wall_s=round(duration,2),per_hour=round(3600*grades['pass']/duration,2),
                    tokens=n,tokens_s=round(1000*n/sum(r['predicted_ms'] for r in calls),2),
                    missing_thinking=sum(not r['thought'] for r in calls),
                    cutoffs=sum(r['finish']=='length' for r in calls))
    all_ids = range(len(TASKS))
    sets = dict(all=all_ids,clear=[i for i in all_ids if not TASKS[i][2]],
                conflicts=[i for i in all_ids if TASKS[i][2]])
    sets.update({f'block{b}':all_ids[b*7:b*7+7] for b in range(3)})
    result = {key:{mode:metrics(ids,mode) for mode in MODES} for key,ids in sets.items()}
    result['decisions'] = {key:Counter(groups['boost',i]['decision']['decision'] for i in sets[key])
                           for key in ('conflicts','clear')}
    solved = {mode:{TASKS[i][0] for i in all_ids if measurement(i,mode)[0]=='pass'} for mode in MODES}
    result['changes'] = {a+'_to_'+b:dict(gained=sorted(solved[b]-solved[a]),lost=sorted(solved[a]-solved[b]))
                         for a,b in [('stock','boost'),('stock','checked'),('boost','checked'),('checked','review')]}
    return result


if __name__=='__main__':
    if len(sys.argv)>1:
        data = collect(Path(sys.argv[1]))
        validate(data)
        (OUT/'run.json').write_text(json.dumps(data,indent=2)+'\n')
    else:
        data = json.loads((OUT/'run.json').read_text())
    print(json.dumps(summary(data),indent=2))
