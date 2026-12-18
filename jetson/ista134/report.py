"""Reconcile new measurements with the exact graded 2K and 32K controls."""
from hashlib import sha256
import json
from pathlib import Path

from jetson.ista133 import grade, report as prior
from jetson.ista134.bundle import TRADED, traded, derive, tasks
from quality.ista110.report import require
from quality.ista131.report import originals

ROOT = prior.ROOT.parent/'lab-134'
TRANSFER = '68777b893447df3a6637e03aed063523b9b5cf8df82f3629ce72e9f1d9b834b1'


def reference():
    before = {r['name']: dict(sha256=r['answer_sha256'], generated=r['generated'],
                              tokens=r['input'], finish=r['finish'], solved=ok)
              for r,ok in originals()}
    grades = json.loads((prior.ROOT/'grades.json').read_text())['quality']
    current = prior.records(prior.ROOT,'confirm')
    prior.paired(current)
    rows = prior.load(current,'quality',512,24)[:20]
    prior.repairs(rows,grades)
    after = {r['name']:dict(r,solved=g['solved']) for r,g in zip(rows,grades,strict=True)}
    require(tuple(k for k in before if before[k]['solved'] != after[k]['solved']) == TRADED,
            'Changed historical results')
    return before, after


def compare(before, after):
    require(before.keys() == after.keys(), 'Different task sets')
    return dict(same_answers=sum(before[k]['sha256'] == after[k]['sha256'] for k in before),
                same_counts=sum(before[k]['generated'] == after[k]['generated'] for k in before),
                gained=[k for k in before if not before[k]['solved'] and after[k]['solved']],
                lost=[k for k in before if before[k]['solved'] and not after[k]['solved']])


def validate_load(rows, label, names, *, mapped=True, checkpoints=1, batch=128):
    count = len(names)
    start, *calls, end = rows[:count+2]
    del rows[:count+2]
    require(start['label'] == end['label'] == label and start['checkpoints'] == checkpoints
            and start['batch'] == batch, 'Unexpected profiles')
    require([r['name'] for r in calls] == list(names) and end['routes'] == end['coding'] == count+1
            and end['four_rows'] and end['graph_hits'] > 0, 'Unexpected sequence or dispatch')
    require(end['min_mib'] >= 1300 and end['max_c'] < 75 and end['restores'] == 0, 'Unsafe load')
    require((end['saves'] > 0) == (batch == 128), 'Unexpected short prompt checkpoints')
    target, draft = end['cuda_mib']
    require(abs(target-(10359.55 if mapped else 11321.55)) < 0.1 and draft == 400.71,
            'Unexpected placement')
    for row in calls:
        require(row['cached'] == 0 and 0 < row['tokens'] <= 2048 and 0 < row['generated'] <= 1024
                and 0 <= row['accepted'] <= row['proposed'] and row['finish'] in ('stop','length')
                and 0 < row['gen_ms'] <= row['seconds']*1000, 'Invalid cold request')
    return calls


def bind(rows, jobs, arm, penalty):
    for r,j in zip(rows,jobs,strict=True):
        require(r['arm'] == arm and r['penalty'] == penalty and r['name'] == j['name']
                and r['prompt_sha256'] == sha256(j['prompt'].encode()).hexdigest(),
                'Wrong task or sampler')


def replay(rows, label, source):
    calls = validate_load(rows, label, TRADED, mapped=label=='mapped8')
    bind(calls, traded(), label, 1.5)
    for row in calls:
        ref = source[row['name']]
        require(all(row[k] == ref[k] for k in ('tokens','sha256','finish','generated')),
                'Cannot reuse grade for '+row['name'])
    return dict(matched=len(calls), passed=[n for n in TRADED if source[n]['solved']],
                seconds=round(sum(r['seconds'] for r in calls),3))


def scored(calls, grades, bank):
    results = {}
    for row, score in zip(calls,grades,strict=True):
        name = row['name']
        prior.check(row,score,bank[name])
        require(name not in results, 'Repeated attempt')
        results[name] = dict(row, solved=score['solved'])
    return results


def metrics(results):
    return dict(passed=[k for k,r in results.items() if r['solved']],
                solves=sum(r['solved'] for r in results.values()),
                cutoffs=sum(r['finish']=='length' for r in results.values()),
                seconds=round(sum(r['seconds'] for r in results.values()),3))


def screen(root, old, current, split):
    rows = prior.records(root,'screen')
    result = dict(gpu8=replay(rows,'gpu8',old), mapped8=replay(rows,'mapped8',split))
    calls = validate_load(rows,'screen',TRADED*2,checkpoints=2,batch=512)
    require(not rows,'Unexpected calls')
    interaction = prior.records(root,'interaction')
    combined = validate_load(interaction,'interaction',TRADED)
    require(not interaction, 'Extra interactions')
    jobs = traded()
    arms = [('zero', calls[:6], jobs, 0.0), ('derive', calls[6:], derive(jobs), 1.5),
            ('interaction', combined, jobs, 0.0)]
    for label, group, prompts, penalty in arms:
        bind(group,prompts,label,penalty)
        grades = json.loads((root/(label+'-grades.json')).read_text())
        tested = scored(group, grades, grade.cases())
        if label != 'derive':
            require(all(r['tokens'] == current[k]['tokens'] for k,r in tested.items()),
                    'Changed input length')
        changes = compare({k:current[k] for k in TRADED}, tested)
        stats = metrics(tested)
        eligible = not changes['lost'] and stats['solves'] >= 5
        result[label] = dict(**stats, changes=changes, eligible=eligible)
    return result


def transfer(root, current):
    rows = prior.records(root,'transfer')
    require(rows.pop(0) == {'router':TRANSFER}, 'Unverified build')
    calls = validate_load(rows,'transfer',current,checkpoints=2,batch=512)
    require(not rows, 'Extra transfer requests')
    bind(calls,tasks(),'transfer',0.0)
    grades = json.loads((root/'transfer-grades.json').read_text())
    candidate = scored(calls, grades, grade.cases())
    require(all(r['tokens'] == current[n]['tokens'] for n,r in candidate.items()), 'Prompt changed')
    screen_calls = prior.records(root,'interaction')[1:-1]
    matched = [r['name'] for r in screen_calls
               if all(r[k] == candidate[r['name']][k] for k in ('sha256','generated','finish'))]
    delta = compare(current,candidate)
    timing = metrics(candidate)
    advance = (matched == list(TRADED) and not delta['lost'] and timing['solves'] >= 19
               and timing['seconds'] <= 1.02*metrics(current)['seconds'])
    return dict(**timing, changes=delta, exact_replays=matched, advance=advance)


def validation(root):
    from quality.ista134 import tasks as fresh, cases
    jobs = fresh()
    bank = cases()
    rows = prior.records(root,'validation')
    before = validate_load(rows,'before',bank,checkpoints=2,batch=512)
    start,*calls,end = rows
    require(start['label'] == end['label'] == 'after' and start['batch'] == 512
            and start['checkpoints'] == 2 and end['min_mib'] >= 1300 and end['max_c'] < 75
            and end['coding'] == end['routes'] == 19 and end['four_rows'] and end['graph_hits'] > 0
            and end['cuda_mib'] == [10359.55,400.71] and end['restores'] >= 8,
            'Qualification load failed')
    answers = {}
    for arm,group,penalty in [('before',before,1.5),('after',calls[:6],0.0)]:
        bind(group,jobs,arm,penalty)
        grades = json.loads((root/(arm+'-grades.json')).read_text())
        answers[arm] = scored(group,grades,bank)
    for x,y in zip(before,calls[:6],strict=True):
        require(x['tokens'] == y['tokens'] <= 2048 and y['cached'] == 0 and y['seconds'] > 0
                and y['finish'] in ('stop','length') and 0 < y['generated'] <= 1024,
                'Wrong fresh inputs')
    old, new = metrics(answers['before']), metrics(answers['after'])
    delta = compare(answers['before'],answers['after'])
    control = prior.records(prior.ROOT,'confirm')
    # Only the optimized B arm restored a checkpoint. Include its cold turns too.
    traces = []
    for i in range(3):
        offset = next(j for j,r in enumerate(control) if r.get('label') == 'B'+str(i))
        traces.extend(control[offset+1:offset+4])
    reference = traces + control[-4:-1]
    for r, ref in zip(calls[6:],reference,strict=True):
        require(r.get('case') == ref.get('case') and r['finish'] == 'stop' and r['seconds'] > 0
                and all(r[k] == ref[k] for k in ('tokens','cached','kind','sha256')),
                'Changed long answer or reuse')
    prior.recall(calls[-3:],('fresh','edit','repeat'))
    def times(group):
        times = [round(sum(r['seconds'] for r in group[i:9:3]),3) for i in range(3)]
        return dict(fresh_prompt=round(sum(r['prompt_ms'] for r in group[:9:3])/1000,3),
                    trace_elapsed=times, capacity=[r['seconds'] for r in group[-3:]])
    a,b = times(reference),times(calls[6:])
    preserved = (b['fresh_prompt'] <= 1.05*a['fresh_prompt'] and b['capacity'][0] <= 1.05*a['capacity'][0]
                 and all(b[k][i] <= a[k][i]+1 for k in ('trace_elapsed','capacity') for i in (1,2)))
    fresh_ok = not delta['lost'] and new['seconds'] <= 1.02*old['seconds']
    return dict(before=old,after=new,changes=delta,reference_long=a,candidate_long=b,
                preserved=preserved, fresh_ok=fresh_ok)


def workstation(root, passed):
    rows = prior.records(root,'workstation')
    repair, first, follow = rows
    expected = next(r for r in prior.records(root,'transfer') if r.get('name') == 'dispatch_wait')
    require(repair['name'] == expected['name'] and repair['name'] in passed
            and repair['sha256'] == expected['sha256'], 'Wrong workstation repair')
    require(first['kind'] == 'first' and follow['kind'] == 'follow'
            and first['match'] and follow['match'], 'Chat recall failed')
    require(all(r['seconds'] > 0 and r['samples'] > 0 and r['max_c'] < 75
                and r['min_mib'] >= 1300 for r in rows), 'Unsafe workstation run')
    return dict(matched=repair['name'], repair_seconds=repair['seconds'],
                first_seconds=first['seconds'], follow_seconds=follow['seconds'])


def report(root=ROOT):
    old, current = reference()
    rows = prior.records(root, 'split')
    split = validate_load(rows, 'split', old)
    require(not rows, 'Extra requests')
    grades = json.loads((root/'split-grades.json').read_text())
    summary = prior.repairs(split,grades)
    changed = {r['name']:dict(r,solved=g['solved']) for r,g in zip(split,grades,strict=True)}
    subset = json.loads((root/'subset.json').read_text())
    require(subset['original_sha256'] == current['migration_order']['sha256']
            and subset['counted'] is False, 'Changed diagnostic')
    tag = dict(name='migration_order', sha256=subset['equivalent_sha256'])
    prior.check(dict(tag,finish='stop'), dict(tag,**subset['diagnostic']),grade.cases()[tag['name']])
    candidate = transfer(root,current)
    return dict(workstation=workstation(root,candidate['passed']),
                original_vs_current=compare(old,current), split=summary, validation=validation(root),
                screen=screen(root,old,current,changed), transfer=candidate,
                original_vs_split=compare(old,changed), current_vs_split=compare(current,changed))


if __name__ == '__main__':
    print(json.dumps(report(), indent=2))
