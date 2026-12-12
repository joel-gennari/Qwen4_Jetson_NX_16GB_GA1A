"""Grade reviewed synthetic functions only in the existing restricted Mac worker."""
import argparse
import ast
import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from textwrap import indent
from time import monotonic

from quality.direct25.cases import BANK, caller_expr, cases, stub
from quality.direct25.client import digest
from quality.direct25.prepare import OLD, read
from quality.repair18.score import source
from quality.round19 import files
from quality.search23 import evaluate as t

METHODS = {'count','index','get','items','keys','values','intersection'}


def replacement(name, answer):
    line = answer.strip()
    if len(line.splitlines()) != 1 or not line.startswith('return'):
        return None
    src = source(name,'xs, k',line)
    if not src or any(isinstance(node,ast.Attribute) and node.attr not in METHODS
                      for node in ast.walk(ast.parse(src))):
        return None
    return src


def new_grade(name, answer, cutoff):
    fn = BANK[name]
    src = None if cutoff else replacement(name,answer)
    if not src:
        return dict(status='cutoff' if cutoff else 'format', checks=[])
    direct, caller = cases(fn)
    with TemporaryDirectory() as tmp:
        metric = Path(tmp)/'metric.py'
        compare = Path(tmp)/'compare.py'
        original = f'def {name}(xs, k):\n    return {stub(fn)}\n'
        client = f'def contrast(xs, k):\n    return {caller_expr(name)}\n'
        metric.write_text(original)
        compare.write_text(f'from metric import {name}\n'+client)
        metric.write_text(metric.read_text().replace('return '+stub(fn),answer.strip()))
        verified = metric.read_text().strip()
        if verified != src or compare.read_text().split('\n',1)[1] != client:
            raise ValueError('Patch mismatch')
        nested = client.replace('    return', indent(verified,'    ')+'\n    return')
        a = t.e.test(name,verified,direct)
        b = t.e.test('contrast',nested,caller)
        return dict(status=a['status'] if a['status']!='pass' else b['status'],
                    checks=a['checks']+b['checks'])


def partners(root):
    refs,_ = t.initial_data(OLD/'search')
    original = t.load(root/'first',t.JOBS)
    wanted = {r['name'] for r in read(OLD/'search/next.jsonl')[-2:]}
    for ref, (row, answer) in zip(refs,original,strict=True):
        name = row['name']
        if name in wanted:
            if ref['original_sha256'] != digest(answer):
                raise ValueError('Changed partner')
            _,partner = t.e.definitions(t.layout.normalize(answer),t.BANK[name][2:4])
            yield name,partner


def previous_grade(name, answer, cutoff, partner):
    task = t.BANK[name]
    a,b = task[2:4]
    correction, = t.e.definitions(answer,[a])
    if cutoff or not correction:
        return dict(status='cutoff' if cutoff else 'format',checks=[])
    src = [correction,partner]
    with TemporaryDirectory() as tmp:
        src = files.materialize(task,src,Path(tmp)/name)
        results = [t.e.test(fn[0],code,fn[4]+fn[5]) for fn,code in zip([a,b],src)]
        results.append(t.e.pipeline(task,src))
        return dict(status=next((p['status'] for p in results if p['status']!='pass'),'pass'),
                    checks=sum((p['checks'] for p in results),[]))


def collect(private, reviewed):
    if (private/'exit').read_text().strip() != '0':
        raise ValueError('Failed dispatch')
    with (private/'guard.csv').open() as stream:
        guard = list(csv.DictReader(stream))
    rows = read(private/'rows.jsonl')
    answers = read(private/'answers.private')
    old = dict(partners(reviewed)) if reviewed else {}
    for row, answer in zip(rows,answers,strict=True):
        if row['answer_sha256'] != digest(answer):
            raise ValueError('Changed reply')
        start = monotonic()
        args = row['name'],answer,row['finish']=='length'
        verdict = previous_grade(*args,old[row['name']]) if reviewed else new_grade(*args)
        row.update(verdict,grade_s=round(monotonic()-start,6))
    return dict(load_s=int((private/'load').read_text()),samples=len(guard),
                max_C=max(float(g['max_C']) for g in guard),
                min_MiB=min(int(g['available_MiB']) for g in guard),rows=rows)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('reviewed',type=Path)
    parser.add_argument('destination',type=Path)
    parser.add_argument('--previous',type=Path,help='Reviewed original Round 23 private directory')
    args = parser.parse_args()
    data = collect(args.reviewed,args.previous)
    with args.destination.open('x') as out:
        print(json.dumps(data,indent=2),file=out)
