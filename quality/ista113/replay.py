"""Compare serial repair policies without using the final tests to select an answer."""
import argparse
from collections import Counter
from dataclasses import replace
import json
from pathlib import Path
from time import monotonic

from quality.grade import grade
from quality.ista110.bundle import verified
from quality.ista110.plan import schedule, digest
from quality.ista110.report import MODELS, answers, report, require
from quality.ista113.probes import PROBES, caller_probes
from quality.ista113.workspace import Project, benchmark
from quality.response_format import function

ROOT = Path(__file__).resolve().parents[2] / 'results/2026-12-17'
REPLAY = [(111, 'confirm', 'guided0'), (112, 'challenge', 'focused0')]
# Order of generation, caller screening, generate all even on success.
POLICIES = {
    'direct': ('A', None, False),
    'specialist': ('C', None, False),
    'example': ('AC', 'example', False),
    'two': ('AC', 'probes', False),
    'three': ('ABC', 'probes', False),
    'eager': ('ABC', 'probes', True),
}


def screen(case, proposals, probes):
    """One immutable parent. Only parseable, reviewed helpers enter the sandbox."""
    start = monotonic()
    parent = Project.original(case)
    checks = [case.example, *caller_probes(case, probes)]
    sources = {}
    for arm, (r, text) in proposals.items():
        if r['finish'] == 'stop':
            _, src = function(text, case.name, case.args)
            if src:
                sources[arm] = src.encode()
    children = parent.fork(list(sources.values())) if sources else ()
    branches = dict(zip(sources, children, strict=True))
    setup = (monotonic() - start) / len(proposals)
    result = {}
    for arm, (r, _) in proposals.items():
        start = monotonic()
        example = passed = False
        if arm in branches:
            child = branches[arm]
            client = replace(case, caller=child.caller.decode())
            verdict = grade('run', client.wrap(child.helper.decode()), checks, islower_check=True)
            example = verdict[0] == 'pass'
            passed = all(v == 'pass' for v in verdict)
        result[arm] = dict(answer_sha256=r['answer_sha256'], example=example, probes=passed,
                           seconds=round(monotonic()-start+setup, 6))
    require(parent == Project.original(case), 'Changed original')
    return result


def select(gates, policy):
    order, key, eager = POLICIES[policy]
    for i, arm in enumerate(order):
        if key is None or gates[arm][key]:
            return arm, order if eager else order[:i+1]
    return None, order


def inputs(stages):
    for n, stage, alt in stages:
        cases, variants = verified(stage)
        arms = dict(A='direct', B=alt, C='guided512')
        if alt is None:
            del arms['B']
        root = ROOT / f'lab-{n}/repairs'
        yield n, stage, root, cases, schedule(cases, variants), arms


def collect(private, stages, probes):
    gates = {m: {} for m in MODELS}
    for n, _, root, cases, jobs, arms in inputs(stages):
        for i, model in enumerate(MODELS):
            by_key = {(r['name'], r['arm']): (r, text)
                      for r, text in answers(root, private / f'review{n}', i, jobs)}
            for case in cases:
                proposals = {a: by_key[case.id, arm] for a, arm in arms.items()}
                gates[model][case.id] = screen(case, proposals, probes)
    return dict(probes_sha256=digest(json.dumps(probes)), gates=gates, workspace=benchmark())


def score(tasks, policy):
    selected = {}
    calls = Counter()
    solved, missed, rejected = [], [], []
    request = screening = grading = 0
    for name, gates, rows, grades in tasks:
        chosen, charged = select(gates, policy)
        calls.update(charged)
        request += sum(rows[a]['seconds'] for a in charged)
        if POLICIES[policy][1]:
            screening += sum(gates[a]['seconds'] for a in charged)
        if chosen is None:
            rejected.append(name)
            continue
        selected[name] = chosen
        final = grades[chosen]
        grading += final.get('grading_seconds', 0)
        (solved if final['solved'] else missed).append(name)
    total = request + screening + grading
    return dict(solves=len(solved), calls=dict(calls), selected=selected,
                failed_final=missed, abstained=rejected, request_s=round(request, 4),
                screen_s=round(screening, 4), final_s=round(grading, 4), seconds=round(total, 4),
                verified_per_hour=round(len(solved)*3600/total, 2))


def evaluate(data, stages=REPLAY, probes=PROBES, policies=POLICIES):
    require(data['probes_sha256'] == digest(json.dumps(probes)), 'Changed probes')
    tasks = {m: [] for m in MODELS}
    for n, stage, root, cases, _, arms in inputs(stages):
        summary = report(root, stage)
        grades = json.loads((root/'grades.json').read_text())
        for i, model in enumerate(MODELS):
            rows = list(map(json.loads, (root/f'{i}.jsonl').read_text().splitlines()))[2:]
            require(all(not summary[model]['arms'][arm]['signal_errors'] for arm in arms.values()),
                    'Thinking signal mismatch')
            for case in cases:
                def group(items):
                    by_arm = {r['arm']: r for r in items if r['name'] == case.id}
                    return {k: by_arm[v] for k, v in arms.items()}
                g = data['gates'][model][case.id]
                final = group(grades[model])
                for k, record in final.items():
                    require(g[k]['answer_sha256'] == record['answer_sha256']
                            and 0 <= g[k]['seconds'] < 6
                            and type(g[k]['probes']) is bool
                            and g[k]['example'] is record.get('example', False)
                            and (not g[k]['probes'] or g[k]['example']), 'Detached screen')
                tasks[model].append((case.id, g, group(rows), final))
    return {m: {p: score(tasks[m], p) for p in policies} for m in MODELS}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reviewed-private', type=Path)
    parser.add_argument('--fresh', action='store_true')
    args = parser.parse_args()
    stages, probes, number = REPLAY, PROBES, 113
    if args.fresh:
        from quality.ista114.repairs import PROBES as probes
        stages, number = [(114, 'branch', 'focused0')], 114
    path = ROOT / f'lab-{number}/screens.json'
    if args.reviewed_private:
        data = collect(args.reviewed_private, stages, probes)
        with path.open('x') as f:
            print(json.dumps(data, indent=2), file=f)
    print(json.dumps(evaluate(json.loads(path.read_text()), stages, probes), indent=2))
