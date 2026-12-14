"""Sequential paired trials with private, restartable device batches."""
import argparse
from collections import Counter
import fcntl
import json
import os
from pathlib import Path
import subprocess

from quality.bench51 import data, score
from quality.loop51 import batch, policies, virtual

MENU = ['direct', 'profile', '0', '1', '2', '3', '4']


def write(path, value):
    content = json.dumps(value, indent=2, sort_keys=True) + '\n'
    if path.exists():
        if path.read_text() != content:
            raise ValueError('Conflicting result at ' + str(path))
        return
    temp = path.with_suffix('.partial')
    temp.write_text(content)
    temp.rename(path)


def private(path):
    root = path.resolve()
    checkout = Path(__file__).resolve().parents[2]
    if root == checkout or checkout in root.parents:
        raise ValueError('Keep trial data outside the checkout')
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    if root.stat().st_mode & 0o077:
        raise ValueError('Use an owner-only working directory')
    return root


def instruction_scores(args, split, answers, root):
    directory = score.export(args.data, 'ifeval', split, answers, root)
    result = directory/'eval_results_strict.jsonl'
    if not result.exists():
        google = args.google.resolve()
        subprocess.run([google/'.venv/bin/python', '-B', '-m', 'instruction_following_eval.evaluation_main',
                        '--input_data='+str(directory/'input.jsonl'),
                        '--input_response_data='+str(directory/'responses.jsonl'),
                        '--output_dir='+str(directory)], cwd=google, check=True,
                       env=dict(PATH=os.defpath, NLTK_DATA=str(google/'nltk_data')),
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return score.collect(args.data, 'ifeval', split, answers, result)


def win_set(grades):
    return {key for key, grade in grades.items() if grade == 'pass'}


def trial(root, tasks, policy, grade, direct=None):
    request, routes = [], {}
    for item in tasks:
        text, key = policies.render(item['prompt'], policy)
        routes[item['id']] = key
        request.append(dict(id=item['id'], prompt=text))
    guards, results, answers = [], [], {}
    for start in range(0, len(request), 10):
        folder = root/f'{policy}-{start:02}'
        subset = request[start:start+10]
        limits, rows, replies = batch.run(folder, subset)
        guards.append(limits)
        results.extend(rows)
        answers.update({item['id']: reply for item, reply in zip(subset, replies)})
        print(root.parent.name, root.name, policy, len(results), '/', len(tasks), flush=True)
    grades = grade(answers, root/(policy+'-grade'))
    for row in results:
        if row['finish'] == 'length':
            grades[row['id']] = 'cutoff'
    correct = win_set(grades)
    base = win_set(direct['grades']) if direct else correct
    summary = dict(solved=len(correct), total=len(tasks), grades=grades,
                   outcomes=dict(Counter(grades.values())), routes=routes,
                   won=sorted(correct-base), lost=sorted(base-correct),
                   tokens=sum(row['predicted_n'] for row in results),
                   seconds=round(sum(row['wall_s'] for row in results), 2),
                   guards=guards, rows=results)
    write(root/(policy+'.json'), summary)
    print(root.parent.name, root.name, policy, summary['outcomes'], flush=True)
    return summary


def functional(trial):
    return trial['solved'] + trial.get('outcomes', {}).get('wrapper', 0)


def choose(trials):
    # Earlier, cheaper-to-adopt policy wins ties. No changes on a tied baseline.
    floor = functional(trials['direct'])
    return max((k for k,v in trials.items() if functional(v) >= floor),
               key=lambda k: trials[k]['solved'])


def develop(run):
    trials = {}
    stale = 0
    for policy in MENU:
        result = run(policy, trials.get('direct'))
        best = choose(trials) if trials else None
        trials[policy] = result
        improved = best != choose(trials)
        stale = 0 if improved else stale + 1
        if (len(trials) >= 6 and stale >= 2) or result['solved'] == result['total']:
            break
    return trials, choose(trials)


def grader(args, name, split, vm):
    if name == 'gsm8k':
        def grade(answers, folder):
            return score.grade_gsm(args.data, split, answers)
    elif name == 'ifeval':
        def grade(answers, folder):
            return instruction_scores(args, split, answers, folder)
    else:
        screen = virtual.Screen(vm, args.data, name, split)
        def grade(answers, folder):
            return screen.grade(answers)
    return grade


def suite_run(args, name, vm):
    def split_run(split):
        tasks = data.load(args.data, name, split)
        root = args.work/name/split
        root.mkdir(parents=True, exist_ok=True)
        grade = grader(args, name, split, vm)
        return lambda policy, direct: trial(root, tasks, policy, grade, direct)

    trials, winner = develop(split_run('dev'))
    summary = dict(development={k: v['solved'] for k,v in trials.items()},
                   selected=winner, eligible=False)
    if winner != 'direct':
        run = split_run('confirm')
        control = run('direct', None)
        candidate = run(winner, control)
        summary.update(confirmation={'direct': control['solved'], winner: candidate['solved']},
                       eligible=(candidate['solved'] >= control['solved']
                                 and functional(candidate) >= functional(control)))
    write(args.work/name/'decision.json', summary)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ('work', 'data', 'wasm', 'google'):
        parser.add_argument('--'+option, type=Path, required=True)
    parser.add_argument('--suite', choices=list(data.SUITES))
    args = parser.parse_args()
    os.umask(0o077)
    args.work = private(args.work)
    names = [args.suite] if args.suite else list(data.SUITES)
    with (args.work/'lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        vm = virtual.Virtual(args.wasm) if set(names) & {'humaneval','mbpp'} else None
        for name in names:
            summary = suite_run(args, name, vm)
            print(name, summary, flush=True)


if __name__ == '__main__':
    main()
