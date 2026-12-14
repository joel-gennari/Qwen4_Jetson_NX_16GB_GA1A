"""Compare the same workflows against each model's own direct control."""
import argparse
from collections import Counter
import fcntl
import json
import os
from pathlib import Path

from portability import engines, workflows
from quality.bench51 import data
from quality.loop51 import campaign, virtual


def stage(root, engine, prompts):
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    jobs = [dict(id=k, prompt=v) for k,v in prompts.items() if v is not None]
    runs, answers = [], {}
    for i in range(0, len(jobs), 10):
        part = jobs[i:i+10]
        guard, rows, outputs = engine.generate(root/f'{i:03}', part)
        if [r['id'] for r in rows] != [q['id'] for q in part] or len(outputs) != len(part):
            raise ValueError('Incomplete or reordered batch')
        for row, raw, task in zip(rows, outputs, part):
            if (row['prompt_sha256'] != engines.digest(task['prompt'])
                    or row['answer_sha256'] != engines.digest(raw)):
                raise ValueError('Mismatched inputs or outputs')
            answers[row['id']] = raw if row['finish'] == 'stop' else ''
        runs.extend(rows)
    return {k:answers.get(k, '') for k in prompts}, runs


def evaluate(root, engine, tasks, grade):
    original = {item['id']:item['prompt'] for item in tasks}
    if len(original) != len(tasks):
        raise ValueError('Duplicate task')
    direct, first = stage(root/'direct', engine, original)
    plans, planning = stage(root/'plan', engine, {k:workflows.planning(q) for k,q in original.items()})
    result = {}
    for name in ('direct','specialist','planned','review'):
        if name == 'direct':
            answers, rows = direct, first
        elif name == 'specialist':
            answers, rows = stage(root/name, engine, {k:workflows.guided(q) for k,q in original.items()})
        else:
            review = name == 'review'
            prior = direct if review else plans
            prompts = {k:workflows.followup(q, prior[k], review=review) if prior[k] else None
                       for k,q in original.items()}
            answers, rows = stage(root/name, engine, prompts)
            rows = (first if review else planning) + rows
        grades = grade(answers, root/(name+'-score'))
        if grades.keys() != original.keys():
            raise ValueError('Incomplete grades')
        for k, text in answers.items():
            if not text:
                grades[k] = 'incomplete'
        success = campaign.win_set(grades)
        base = campaign.win_set(result['direct']['grades']) if result else success
        tokens = [r['predicted_n'] for r in rows]
        result[name] = dict(grades=grades, outcomes=dict(Counter(grades.values())),
                            solved=len(success), won=sorted(success-base), lost=sorted(base-success),
                            gain=len(success)-len(base), calls=len(rows),
                            tokens=sum(tokens) if None not in tokens else None,
                            seconds=round(sum(r['wall_s'] for r in rows), 2))
    return result


def changes(previous, current):
    if previous['experiment'] != current['experiment']:
        raise ValueError('Different questions, workflows or scoring rules')
    return {s:{k:run['gain']-previous['results'][s][k]['gain'] for k,run in entries.items()}
            for s,entries in current['results'].items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('work','config','data','google','wasm'):
        parser.add_argument('--'+name, type=Path, required=True)
    parser.add_argument('--prior', type=Path)
    parser.add_argument('--suite', choices=list(data.SUITES))
    parser.add_argument('--split', choices=data.SPLITS, default='confirm')
    args = parser.parse_args()
    os.umask(0o077)
    root = campaign.private(args.work)
    engine = engines.engine(json.loads(args.config.read_text()))
    suites = [args.suite] if args.suite else list(data.SUITES)
    bank = {s:data.load(args.data,s,args.split) for s in suites}
    modules = [workflows, virtual, data, campaign.score]
    experiment = dict(split=args.split, questions=engines.identity(bank),
                      workflows=engines.identity([[workflows.guided(t['prompt']) for t in ts]
                                                  for ts in bank.values()]),
                      protocol=engines.identity([Path(m.__file__).read_text() for m in modules]))
    prior = json.loads(args.prior.read_text()) if args.prior else None
    if prior and prior['experiment'] != experiment:
        raise ValueError('Recreate the baseline using this protocol')
    with (root/'lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        report = dict(experiment=experiment, model=engine.config)
        campaign.write(root/'manifest.json', report)
        vm = virtual.Virtual(args.wasm) if {'humaneval','mbpp'} & set(suites) else None
        report['results'] = {}
        for name, tasks in bank.items():
            scoring = campaign.grader(args, name, args.split, vm)
            scores = evaluate(root/name, engine, tasks, scoring)
            report['results'][name] = scores
            print(name, {k:r['gain'] for k,r in scores.items()}, flush=True)
        if prior:
            report['change_in_gain'] = changes(prior, report)
        campaign.write(root/'report.json', report)


if __name__ == '__main__':
    main()
