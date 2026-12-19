"""Review both model workflows before grading complete synthetic repairs on the Mac."""
import argparse
import json
from pathlib import Path
import re
import tempfile
import time
from unittest.mock import patch

from ga1a_os import ista_harness as ista, project
from jetson.ista136.bundle import fixture
from jetson.ista136.review import apply
from jetson.ista137.bundle import bank, digest, parts_for
from jetson.ista137.review import display, score
from jetson.ista138 import bundle
from quality.ista110.report import require


def proposals(folder, rows):
    """Bind every private answer to a receipt before applying any reviewed changes."""
    jobs = {j['name']: j for j in bank('first') + bank('challenge')}
    groups = {}
    for index, row in enumerate(rows):
        require(row['index'] == index and row['finish'] in ('stop', 'length'), 'Check request order')
        require(row['model'] in ('ista', 'qwen4') and row['name'] in jobs, 'Unknown model or fixture')
        key = row['name'], row['model'], row['budget']
        reply = (folder / f'{index:02}.private').read_bytes().decode('utf-8')
        require(digest(reply) == row['sha256'], 'Different proposal since review')
        groups.setdefault(key, []).append((row, reply))
    for (name, model, budget), calls in groups.items():
        expected = ['both'] if model == 'ista' else jobs[name]['targets']
        require(sorted(r['target'] for r, _ in calls) == sorted(expected), 'Incomplete or duplicate proposal')
    return jobs, groups


def proposal(ws, row, reply, parts, prior=''):
    if row['finish'] == 'length':
        return 'cutoff', []
    pull = re.fullmatch(r'(READ|SEARCH) [^\r\n]{1,256}', reply)
    if pull:
        return pull[1].lower(), []
    try:
        if row['model'] == 'ista':
            original = ista.parse_pair(ws, parts, prior) if prior else []
            changes = ista.corrected_pair(ws, parts, original, reply)
        else:
            file, body = project.parse_patch(reply, parts)
            if file.name != row['target']:
                return 'wrong_file', []
            body = ws.normalized(file, body)
            if body == file.text:
                return 'format', []
            changes = [(file, body)]
    except ValueError:
        return 'format', []
    if ista.syntax_issue(changes):
        return 'syntax', []
    return 'applied', changes


def inspect_pair(ws, job, calls, preview, prior=''):
    # Each Qwen4 request saw its own selection from the original files. Do not
    # let a patch match a sibling's excerpts, or a prior proposed replacement.
    statuses, changes, evidence = [], [], []
    for row, reply in calls:
        if row['model'] == 'ista':
            parts = parts_for(ws, job)
        else:
            from jetson.ista138.bundle import single
            parts = single(ws, job, row['target'])[0]
        status, edits = proposal(ws, row, reply, parts, prior)
        if preview:
            print(row['index'], row['name'], row['model'], row['budget'], row['target'], status)
            display(reply, edits)
        statuses.append(status)
        changes.extend(edits)
        evidence.extend(parts)
    failure = next((s for s in statuses if s != 'applied'), None)
    if 'cutoff' in statuses:
        failure = 'cutoff'
    files = None
    if not preview and not failure:
        require(sorted(s.name for s, _ in changes) == sorted(job['targets']), 'Unexpected edit scope')
        files = apply(ws, job, evidence, changes)
    return statuses, failure or 'applied', files


def evaluate(folder, rows, approval, priors=None, collect=False):
    receipt = digest(json.dumps(rows, sort_keys=True))
    preview = approval is None
    require(preview or receipt == approval, 'Review the changed receipts again')
    jobs, groups = proposals(folder, rows)
    hard = {j['name'] for j in bank('challenge')}
    results = []
    failures = {}
    for (name, model, budget), calls in groups.items():
        job = jobs[name]
        with fixture(job) as ws:
            start = time.monotonic()
            prior = (priors or {}).get(name, '')
            statuses, delivery, files = inspect_pair(ws, job, calls, preview, prior)
            if preview:
                continue
            stage = 'component' if name in hard else 'grid'
            visible = score(job, files, stage, True) if files else None
            issue = visible.pop('feedback') if visible else ista.FORMAT
            if issue:
                failures[name] = issue
            elapsed = time.monotonic() - start
            start = time.monotonic()
            result = score(job, files, stage, False) if files else None
            results.append(dict(name=name, model=model, budget=budget,
                                answers=[r['sha256'] for r, _ in calls], edits=statuses,
                                delivery=delivery, visible=visible, verify_ms=round(1000 * elapsed, 3),
                                result=result, grade_ms=round(1000 * (time.monotonic() - start), 3)))
            if collect:
                results[-1]['issue_sha256'] = digest(issue) if issue else ''
    if preview:
        print('Review digest', receipt)
    else:
        if collect:
            (folder/'failures.private').write_text(json.dumps(failures))
        print(json.dumps(results, indent=2))


def review(folder, label, approval=None, source=None):
    from jetson.ista138.report import measured
    with tempfile.TemporaryDirectory() as home, patch.dict('os.environ', HOME=home, USERPROFILE=home):
        rows = measured(folder, label)[0]
        priors = {}
        if label == bundle.RETRY:
            previous, _ = measured(source, 'ista2048')
            for row, job in zip(rows, bundle.corrections(source), strict=True):
                job.pop('prompt')
                require(all(row[k] == v for k, v in job.items()), 'Wrong correction prompt')
                if not row['regenerate']:
                    original, = (r for r in previous if r['name'] == row['name'])
                    prior = (source/f"{original['index']:02}.private").read_text()
                    require(digest(prior) == row['prior_sha256'], 'Prior changed')
                    priors[row['name']] = prior
        evaluate(folder, rows, approval, priors, collect=label in ('ista2048', 'ista4096', 'ista4096more'))


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('folder', type=Path)
    cli.add_argument('label')
    cli.add_argument('--approve-reviewed')
    cli.add_argument('--source', type=Path)
    args = cli.parse_args()
    review(args.folder, args.label, args.approve_reviewed, args.source)
