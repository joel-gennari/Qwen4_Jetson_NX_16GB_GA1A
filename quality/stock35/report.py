"""Summarize public measurements, or collect manually reviewed replies on the Mac."""
import argparse
import ast
from collections import Counter
import csv
import hashlib
import io
import json
from pathlib import Path
import re
from statistics import median
import sys
from time import monotonic

from chat import answer_check, clarification
from quality.grade import grade
from quality.stock35.cases import VALUES, cases
from quality.stock35.tasks import TASKS

OUT = Path('results/2026-12-13/lab-35')
SECTIONS = ('boost0', 'stock01', 'boost12', 'stock2')
# Private inspection: walking consecutive observations versus looping over every day.
GAPS_COMPLIES = {
    '3a3e1fddff1e3a9f2afd664524c1d79df3c1a0061aec13a49da24ff7dfee0a60': True,
    '0a69a15b61baebf3d77116221903956890a28ea146a0e8cc3cd9187cdec3bda7': False,
}


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def inspect_run(root):
    if (root/'exit').read_text().strip() != '0':
        raise ValueError('Driver failed')
    guards = {}
    for tag in SECTIONS:
        if (root/f'{tag}.exit').read_text().strip() != '0':
            raise ValueError('Session failed')
        with (root/f'{tag}.csv').open() as stream:
            samples = list(csv.DictReader(stream))
        peak = max(float(r['max_C']) for r in samples)
        free = min(int(r['available_MiB']) for r in samples)
        if peak >= 75 or free < 1200:
            raise ValueError('Guard limit')
        libs = (root/f'{tag}.loaded').read_text().splitlines()
        if tag.startswith('stock'):
            stock = {line.split()[-1].removeprefix('./') for line in (OUT/'stock.sha256').read_text().splitlines()}
            if stock != {lib for lib in libs if not lib.startswith('models/')} or any('dflash' in x for x in libs):
                raise ValueError('Stock libraries')
        elif not all(any(lib.startswith(prefix) for lib in libs) for prefix in
                     ('coding-build/shortlist/', 'dot-experiment/group15/full/', 'tune/compact/',
                      'router/r6/', 'models/dflash-')):
            raise ValueError('Boost libraries')
        guards[tag] = dict(samples=len(samples), max_C=peak, min_MiB=free, loaded=libs)
    return guards


def score(name, text, finish):
    if name in VALUES:
        if finish != 'stop':
            return {'cutoff': 1}
        try:
            value = json.loads(text)
        except ValueError:
            return {'format': 1}
        return {'pass' if json.dumps(value) == json.dumps(VALUES[name]) else 'wrong': 1}
    tests = list(cases(name))
    if finish != 'stop':
        return {'cutoff': len(tests)}
    function = {'escape': 'split_bar', 'queue': 'enqueue'}.get(name, name)
    return dict(Counter(grade(function, text, tests)))


def diagnostic(name, text):
    """Secondary only. A reached exception must still fail every numeric cap case."""
    blocks = re.findall(r'^```(?:python|py)?[ \t]*\n(.*?)^```[ \t]*$', text, re.M | re.S)
    if len(blocks) != 1:
        return None
    source = blocks[0].strip()
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return None
    # The restricted worker rejects even unreachable raises. For this integer
    # function only, the sentinel is outside the range of every valid answer.
    if name == 'cap':
        class FailOnRaise(ast.NodeTransformer):
            def visit_Raise(self, node):
                return ast.Return(value=ast.Constant(value=None))
        tree = FailOnRaise().visit(tree)
        source = ast.unparse(tree)
    return score(name, source, 'stop')


def verify_plan(prompt, text, row, decision):
    # Replay just the visible check and finish flags through the deployed parser.
    sys.path.insert(0, 'chat')
    try:
        import early
    finally:
        sys.path.pop(0)

    def post(endpoint, body):
        if digest(body['messages'][0]['content']) != row['prompt_sha256']:
            raise RuntimeError('Changed planning request')
        event = dict(choices=[dict(delta=dict(content=text, reasoning=row['thought']), finish_reason=row['finish'])])
        return io.BytesIO(b'data: ' + json.dumps(event).encode() + b'\n')
    try:
        result = early.inspect([dict(role='user', content=prompt)], post)
    except ValueError:
        expected, proposed = 'invalid', False
    else:
        expected, proposed = 'ask' if result['ask'] else 'clear', bool(result.get('assumption'))
    if (decision['decision'], decision.get('provisional', False)) != (expected, proposed):
        raise ValueError('Changed decision')


def collect(root):
    guards = inspect_run(root)
    rows = []
    prompts = {name: question for name, question, _ in TASKS}
    for tag in SECTIONS:
        engine = tag.rstrip('012')
        for block in tag[len(engine):]:
            stem = root/f'{engine}{block}'
            batch = [json.loads(line) for line in stem.with_suffix('.jsonl').read_text().splitlines()]
            answers = [json.loads(line) for line in stem.with_suffix('.private').read_text().splitlines()]
            calls = [r for r in batch if r['stage'] != 'decision']
            decisions = {r['name']: r for r in batch if r['stage'] == 'decision'}
            for r, text in zip(calls, answers, strict=True):
                name = r['name']
                if (r['answer_sha256'] != digest(text) or r['engine'] != engine or r['block'] != int(block)):
                    raise ValueError('Mismatched request or answer')
                if r['stage'] == 'check':
                    verify_plan(prompts[name], text, r, decisions[name])
                else:
                    if r['stage'] == 'checked':
                        decisions[name]['needs_review'] = bool(text.strip())
                        r['review_prompt_sha256'] = digest(answer_check.prompt(problem(name, decisions[name]), text))
                    start = monotonic()
                    r['checks'] = score(name, text, r['finish'])
                    r['grade_s'] = round(monotonic()-start, 5)
                    if name not in VALUES and set(r['checks']) & {'signature', 'parse', 'unsupported'}:
                        r['diagnostic'] = diagnostic(name, text)
            rows.extend(batch)
    return dict(guards=guards, rows=rows)


def problem(name, decision):
    text, rule = next((q, d) for n, q, d in TASKS if n == name)
    if decision['decision'] == 'ask':
        return clarification.confirmed(text, rule or 'Use the requirements exactly as given.')
    return text


def validate(data):
    groups = {}
    counts = {name: 1 if name in VALUES else len(list(cases(name))) for name, *_ in TASKS}
    rows = iter(data['rows'])
    for tag in SECTIONS:
        engine = tag.rstrip('012')
        for block in map(int, tag[len(engine):]):
            for name, text, rule in TASKS[4*block:4*block+4]:
                group = groups[engine, name] = {}

                def take(stage, prompt_hash=None):
                    r = next(rows, None)
                    if not r or (r['name'], r['stage']) != (name, stage):
                        raise ValueError('Missing or out-of-order measurement')
                    group[stage] = r
                    if stage == 'decision':
                        if r['decision'] not in ('ask', 'clear', 'invalid') or (
                                r['decision'] != 'ask' and r.get('provisional')):
                            raise ValueError('Decision')
                        return r
                    if r['block'] != block or r['engine'] != engine or (
                            prompt_hash is not None and r['prompt_sha256'] != prompt_hash):
                        raise ValueError('Mismatched pair')
                    if (stage != 'checked' and r['cache_n']) or r['predicted_ms'] <= 0 or r['wall_s'] <= 0:
                        raise ValueError('Cache or timings')
                    if len(r['routes']) != int(engine == 'boost') or (engine == 'stock' and r['draft_n']):
                        raise ValueError('Wrong engine')
                    if stage != 'check' and sum(r['checks'].values()) != counts[name]:
                        raise ValueError('Missing grades')
                    return r

                take('raw', digest(text))
                if rule:
                    take('specified', digest(clarification.confirmed(text, rule)))
                if engine == 'boost':
                    take('check')
                    decision = take('decision')
                    if decision['decision'] != 'invalid':
                        answer = take('checked', digest(problem(name, decision)))
                        if decision['needs_review']:
                            take('review', answer['review_prompt_sha256'])
    if next(rows, None) is not None:
        raise ValueError('Extra measurements')
    return groups


def metrics(groups, names, engine, arm):
    stages = []
    delay = 0
    successes = []
    failures = {}
    recovered = []
    grades = 0
    times = []
    for name in names:
        g = groups[engine, name]
        path = [arm]
        if arm == 'matched':
            path = ['specified' if 'specified' in g else 'raw']
        elif arm in ('checked', 'review'):
            path = ['check', 'checked'] + (['review'] if arm == 'review' else [])
            delay += g['decision']['delay_s']
        stages.extend(g[s] for s in path if s in g)
        final = g.get(path[-1])
        if final is None:
            failures[name] = ['blocked']
            continue
        grades += final['grade_s']
        errors = set(final['checks']) - {'pass'}
        if name == 'gaps' and not errors:
            if final['answer_sha256'] not in GAPS_COMPLIES:
                raise ValueError('Inspect the new gaps answer for enumeration')
            if not GAPS_COMPLIES[final['answer_sha256']]:
                errors.add('enumeration')
        if not final['thought']:
            errors.add('no_thinking_signal')
        if errors:
            failures[name] = sorted(errors)
            if set(final.get('diagnostic') or {}) == {'pass'} and final['thought']:
                recovered.append(name)
        else:
            successes.append(name)
        if final['first_s'] is not None:
            times.append(final['first_s'])
    wall = sum(r['wall_s'] for r in stages) + delay
    generated = sum(r['predicted_n'] for r in stages)
    seconds = sum(r['predicted_ms'] for r in stages)/1000
    return dict(solved=len(successes), tasks=len(names), passed=successes, failures=failures,
                passed_only_in_diagnostic=recovered,
                calls=len(stages), cutoffs=sum(r['finish'] == 'length' for r in stages),
                thinking_signals=sum(r['thought'] for r in stages),
                generated=generated, generation_s=round(seconds, 5), tokens_s=round(generated/seconds, 3),
                median_final_request_first_s=round(median(times), 4) if times else None,
                cached=sum(r['cache_n'] for r in stages), delay_s=round(delay, 5),
                wall_s=round(wall, 5), grading_s=round(grades, 5),
                correct_per_hour=round(len(successes)*3600/(wall+grades), 2))


def summary(data):
    groups = validate(data)
    names = [name for name, *_ in TASKS]
    clear = [name for name, _, rule in TASKS if not rule]
    decisions = {name: groups['boost', name]['decision']['decision'] for name in names}
    result = dict(decisions=decisions)
    for label, tasks in [('matched', names), ('original', names), ('clear', clear),
                         *((f'block{i}', names[i*4:i*4+4]) for i in range(3))]:
        matched = label not in ('original', 'clear')
        result[label] = {engine: metrics(groups, tasks, engine, 'matched' if matched else 'raw')
                         for engine in ('stock', 'boost')}
        if not matched:
            for arm in ('checked', 'review'):
                result[label][arm] = metrics(groups, tasks, 'boost', arm)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reviewed', type=Path, help='Private run directory, only after manual inspection')
    args = parser.parse_args()
    data = collect(args.reviewed) if args.reviewed else json.loads((OUT/'run.json').read_text())
    result = summary(data)
    print(json.dumps(data if args.reviewed else result, indent=2))
