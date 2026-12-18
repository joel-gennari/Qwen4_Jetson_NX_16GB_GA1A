"""Review proposals first, build retry inputs from public checks, then score in isolation."""
import argparse
from difflib import unified_diff
import json
from pathlib import Path
import tempfile
import time
from unittest.mock import patch

from ga1a_os import ista_harness as ista, project
from jetson.ista136.bundle import fixture
from jetson.ista136.review import apply
from jetson.ista137 import bundle
from jetson.ista137.report import measured
from quality.ista110.report import require


def inspect(ws, parts, row, text, prior, retry_pair):
    if row['finish']!='stop':
        return 'cutoff', [], 'The previous answer exceeded the reply limit.'
    if prior:
        require(bundle.digest(prior)==row['prior_sha256'],'Different first proposal')
    if 'target' in row and not text.startswith('EDIT '+row['target']+'\n'):
        return 'format', [], bundle.FORMAT
    changes = ista.parse_pair(ws,parts,prior) if prior and not retry_pair else []
    try:
        changes = ista.corrected_pair(ws, parts, changes, text)
    except ValueError:
        return 'format', [], bundle.FORMAT
    issue = ista.syntax_issue(changes)
    return ('syntax',[],issue) if issue else ('applied',changes,'')


def display(text, changes):
    if not changes:
        print(project.clean(text))
    for snap,after in changes:
        diff = unified_diff(snap.text.splitlines(),after.splitlines(),n=1,lineterm='')
        print(project.clean('\n'.join(diff)))


def score(job, files, stage, visible):
    name = job['name']
    if stage=='diagnostic':
        from quality import ista136
        from quality.ista136 import fresh
        return None if visible else (fresh if name=='ferry' else ista136).grade(name,files)
    if visible and stage in ('component','focused','rebuild'):
        from quality.ista137.expanded import components
        return components(name,files)
    if visible and stage in ('grid','repair','challenge','final','component','focused'):
        from quality.ista137 import expanded
        return expanded.verify(name,files,challenge=stage in ('challenge','final','component','focused','recheck','rebuild'))
    if stage in ('challenge','final','component','focused','rebuild'):
        from quality.ista137 import challenge
        return challenge.grade(name,files)
    from quality import ista137
    held = name in {j['name'] for j in ista137.tasks(True)}
    return (ista137.verify if visible else ista137.grade)(name,files,held=held)


def review(folder, stage, source, approval):
    scoring = 'focused' if stage=='recheck' else stage
    if stage=='recheck':
        stage = 'final'
    rows,_ = measured(folder,stage)
    expected = list(bundle.requests(stage,source))
    receipt = bundle.digest(json.dumps(rows,sort_keys=True))
    if approval is not None:
        require(receipt==approval,'Review the changed receipts again')
    jobs = {job['name']:job for job in bundle.bank(stage)}
    results, failures, reviewed = [], {}, []
    for row,request in zip(rows,expected,strict=True):
        request.pop('prompt')
        require(all(row[k]==v for k,v in request.items()),'Changed request')
        item = {k:row[k] for k in ('index','name','arm','sha256')}
        job = jobs[row['name']]
        reply = (folder/f"{row['index']:02}.private").read_text()
        require(bundle.digest(reply)==row['sha256'],'Changed proposal')
        prior = '' if stage in ('first','grid','challenge','component') else bundle.original(source,job,stage)
        retry_pair = False
        if stage=='diagnostic':
            retry_pair = job['name']=='courier'
        if stage in ('retry','repair','final','focused','rebuild'):
            retry_pair = json.loads((source/'failures.private').read_text())[job['name']][1]
        with fixture(job) as ws:
            parts = bundle.parts_for(ws,job)
            started = time.monotonic()
            status,changes,issue = inspect(ws,parts,row,reply,prior,retry_pair)
            if approval is None:
                print(row['index'],row['name'],row['arm'],status)
                display(reply,changes)
                continue
            visible = files = None
            if changes:
                files = apply(ws,job,parts,changes)
                visible = score(job,files,scoring,True)
                if visible:
                    issue = visible.pop('feedback')
                    require(bool(issue)==(visible['passed']<visible['total']),'Feedback mismatch')
            if issue and stage in ('first','grid','challenge','component'):
                failures[job['name']] = (issue,not changes)
            item.update(delivery=status,visible=visible,verify_ms=round((time.monotonic()-started)*1000,3),
                        issue_sha256=bundle.digest(issue) if issue else '')
            reviewed.append((job,files))
            results.append(item)
    if approval is None:
        print('Review digest',receipt)
        return
    # Freeze the visible-only selection before reading any hidden result.
    if stage in ('first','grid','challenge','component'):
        (folder/'failures.private').write_text(json.dumps(failures))
    for (job,files),item in zip(reviewed,results,strict=True):
        start = time.monotonic()
        item['result'] = score(job,files,scoring,False) if files else None
        item['grade_ms'] = round((time.monotonic()-start)*1000,3)
    print(json.dumps(results,indent=2))


if __name__=='__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('folder',type=Path)
    cli.add_argument('stage',choices=('first','retry','diagnostic','grid','repair','challenge','final','component','focused','recheck','rebuild'))
    cli.add_argument('--source',type=Path)
    cli.add_argument('--approve-reviewed')
    args = cli.parse_args()
    with tempfile.TemporaryDirectory() as home, patch.dict('os.environ',HOME=home,USERPROFILE=home):
        review(args.folder,args.stage,args.source,args.approve_reviewed)
