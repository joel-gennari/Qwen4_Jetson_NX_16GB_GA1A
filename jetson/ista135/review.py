"""Inspect synthetic edits before replaying a digest-bound pair on disposable copies."""
import argparse
import ast
import re
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import time
from unittest.mock import patch

from ga1a_os import project
from jetson.ista135.bundle import FILES, JOINT, TARGETS, fixture, render
from quality.ista110.report import require


def tool_request(text):
    if text and all(line in {'READ '+name for name in FILES} for line in text.splitlines()):
        return 'redundant_read'
    if text.startswith('SEARCH ') and '\n' not in text:
        return 'search'
    return None


def proposal(ws, job, row, text):
    if row['finish'] != 'stop':
        return 'cutoff', None
    request = tool_request(text)
    if request:
        return request, None
    target = row['target']
    _, parts = render(ws, job, target)
    try:
        original, revised = project.parse_patch(text, parts)
    except ValueError:
        return 'format', None
    if original.name != target:
        return 'wrong_file', None
    revised = ws.normalized(original, revised)
    if revised == original.text:
        return 'unchanged', None
    return 'applicable', (original, revised)


def apply_pair(ws, job, changes):
    require(tuple(f.name for f,_ in changes) == TARGETS, 'Incomplete proposal')
    caller = ws.read('caller.py')
    require(caller.text == job['files']['caller.py'], 'Stale caller')
    for original, _ in changes:
        ws.check(original)
    for original, revised in changes:
        ws.check(caller)
        backup = ws.apply(original, revised, approved=True)
        require(backup.read_bytes() == job['files'][original.name].encode(), 'Backup mismatch')
    ws.check(caller)
    files = {name:ws.read(name).text for name in FILES}
    require(all(files[f.name] == revised for f,revised in changes), 'Application mismatch')
    return files


def replacements(job, text):
    """Only for this bank's two complete, single-function source files."""
    fence = re.fullmatch(r'`{3}(?:python|py)?[ \t]*\n(.*?)\n`{3}',text,re.S|re.I)
    code = fence[1] if fence else text
    try:
        first,second = ast.parse(code).body
    except (ValueError, SyntaxError, RecursionError):
        return None
    blocks = []
    for target, fn in zip(TARGETS,(first,second),strict=True):
        old = job['files'][target].removesuffix('\n')
        expected, = ast.parse(old).body
        if (not isinstance(fn,ast.FunctionDef) or fn.decorator_list or fn.returns
                or getattr(fn,'type_params',()) or fn.name != expected.name
                or ast.dump(fn.args) != ast.dump(expected.args)):
            return None
        new = ast.get_source_segment(code,fn)
        blocks.append(f'EDIT {target}\n<<<<<<< SEARCH\n{old}\n=======\n{new}\n>>>>>>> REPLACE')
    return blocks


def targets(row, text, job=None):
    if row['arm'] not in JOINT:
        return [(row,text)]
    boundary = '\nEDIT second.py\n'
    if tool_request(text):
        texts = (text,text)
    elif row['arm'] == 'functions':
        texts = replacements(job,text) or ('','')
    elif text.count(boundary) == 1:
        first, second = text.split(boundary)
        texts = (first, 'EDIT second.py\n'+second)
    else:
        texts = (text,'')
    return [(dict(row,target=name),part) for name,part in zip(TARGETS,texts,strict=True)]


def review(folder, label, approval=None):
    from jetson.ista135.report import measured
    from quality.ista135 import tasks, grade
    calls = measured(folder,label)[0]
    digest = sha256(json.dumps(calls, sort_keys=True).encode()).hexdigest()
    if approval is not None:
        require(approval == digest, 'Receipts changed since review')
    jobs = {j['name']:j for j in tasks(held=label in ('confirm','matched'))}
    results = []
    width = 1 if label in ('joint','confirm','matched') else 2
    for index in range(0,len(calls),width):
        pair = calls[index:index+width]
        job = jobs[pair[0]['name']]
        item = dict(name=job['name'], arm=pair[0]['arm'], edits=[], answers=[], result=None)
        with fixture(job) as ws:
            changes = []
            for row in pair:
                text = (folder/f"{row['index']:02}.private").read_text()
                require(sha256(text.encode()).hexdigest() == row['sha256'], 'Changed answer')
                item['answers'].append(row['sha256'])
                for request, block in targets(row,text,job):
                    status, change = proposal(ws, job, request, block)
                    item['edits'].append(status)
                    if change:
                        changes.append(change)
                    if approval is None:
                        print(row['index'], job['name'], row['arm'], request['target'], status)
                        print(project.clean(change[1] if change else block or text))
            start = time.monotonic()
            if approval is not None and len(changes) == 2:
                item['result'] = grade(job['name'], apply_pair(ws, job, changes), held=label in ('confirm','matched'))
            item['verify_ms'] = round((time.monotonic()-start)*1000,3)
            results.append(item)
    if approval is None:
        print('Review digest', digest)
    else:
        print(json.dumps(results, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    parser.add_argument('label',choices=('paired','iq1','joint','confirm','matched'))
    parser.add_argument('--approve-reviewed')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as home, patch.dict('os.environ',HOME=home):
        review(args.folder,args.label,args.approve_reviewed)
