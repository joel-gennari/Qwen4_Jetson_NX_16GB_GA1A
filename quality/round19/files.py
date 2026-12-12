"""Recheck credited two-file patches as files without importing generated modules."""
import argparse
import ast
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import time

from quality.round19 import prepare as p, evaluate as e, report
from quality.round19.caller_extra import EXTRA


def materialize(task, src, root):
    name, _, a, b, caller = task
    root.mkdir()
    paths = [root/(t[0]+'.py') for t in [a,b]]
    imports = []
    for path, fn in zip(paths, [a,b]):
        path.write_text(f'def {fn[0]}({fn[1]}):\n    return {fn[3]}\n')
        imports.append(f'from {fn[0]} import {fn[0]}')
    pipeline = root/'pipeline.py'
    caller_src = '\n'.join(imports) + f'\n\ndef process({caller[0]}):\n    return {caller[1]}\n'
    pipeline.write_text(caller_src)
    for path, code in zip(paths, src):
        if ast.dump(ast.parse(path.read_text())) == ast.dump(ast.parse(code)):
            raise ValueError('Unchanged module')
        path.write_text(code+'\n')
    for path in paths+[pipeline]:
        compile(path.read_text(), path.name, 'exec')
    recovered = e.definitions('\n'.join(path.read_text() for path in paths), [a,b])
    if pipeline.read_text() != caller_src or recovered != src:
        raise ValueError('Patch changed during round trip')
    return recovered


def reread(folder, stage, private):
    records = p.read(folder/(stage+'.jsonl'))
    answers = p.read(private/'answers.private')
    if len(records) != len(answers) or any(e.digest(a) != r['answer_sha256'] for r,a in zip(records,answers)):
        raise ValueError('Unexpected answers')
    return list(zip(records, answers))


def check(label, first, retry):
    folder = p.ROOT/label
    report.report(label)
    baseline = reread(folder, 'first', first)
    retries = reread(folder, 'next', retry)
    combined = {r['name']: r for r in p.read(folder/'combined.jsonl')}
    rows = []
    with TemporaryDirectory() as tmp:
        for task, (initial, answer) in zip(p.bank(label), baseline):
            name, _, a, b, _ = task
            if not report.solved(combined.get(name, initial)):
                continue
            start = time.monotonic()
            src = e.definitions(answer, [a,b])
            for r, text in retries:
                if r['arm']=='rewrite' and r['name']==name:
                    part = r['part']
                    src[part], = e.definitions(text, [(a,b)[part]])
            recovered = materialize(task, src, Path(tmp)/name)
            file_s = time.monotonic()-start
            checks = [e.test(fn[0], code, fn[4]+fn[5]) for fn, code in zip([a,b], recovered)]
            checks.append(e.pipeline(task, recovered))
            if not all(x['status']=='pass' for x in checks):
                raise ValueError('File recheck failed')
            elapsed = time.monotonic()-start
            extended = list(EXTRA.get(name, []))
            if name == 'sku_import':
                # Post-hoc inspection found omitted ASCII whitespace in this candidate.
                extended.extend([(["a"+sep+"b", [["AB", 3]]], 3) for sep in ("\f", "\v")])
            extra = e.pipeline((*task[:4], (*task[4][:2], extended, [])), recovered)['checks'] if extended else []
            rows.append(dict(name=name, extra=extra, cases=sum(len(c['checks']) for c in checks),
                             file_s=round(file_s,6), total_s=round(elapsed,6)))
    return rows


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('label', choices=['projects','projects_check'])
    parser.add_argument('--first', type=Path, required=True)
    parser.add_argument('--retry', type=Path, required=True)
    print(json.dumps(check(**vars(parser.parse_args())),indent=2))
