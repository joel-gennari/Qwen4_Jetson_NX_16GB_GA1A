"""Review every synthetic response before any isolated application or grading."""
import argparse
from difflib import unified_diff
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import time
from unittest.mock import patch

from ga1a_os import ista_harness as ista, project
from jetson.ista136.bundle import fixture, render
from jetson.ista136.report import measured, workstation
from quality.ista110.report import require
from quality.ista136 import grade, tasks


def apply(ws, job, parts, changes):
    backups = ws.apply_pair(changes,[p.file for p in parts],approved=(True,True))
    for (file,revised),backup in zip(changes,backups,strict=True):
        require(backup.read_bytes()==job['files'][file.name].encode()
                and ws.read(file.name).text==revised,'Save mismatch')
    return {path:(ws.root/path).read_text() for path in job['files']}


def review(folder, stage, approval):
    rows = workstation(folder) if stage=='workstation' else measured(folder,stage)[0]
    receipt = sha256(json.dumps(rows,sort_keys=True).encode()).hexdigest()
    if approval is not None:
        require(receipt==approval,'Different proposals since review')
    if stage=='fresh':
        from quality.ista136 import fresh
        jobs = {j['name']:(j,fresh.grade) for j in fresh.tasks()}
    else:
        from functools import partial
        banks = (False,True) if stage=='trace' else (stage=='confirm',)
        jobs = {j['name']:(j,partial(grade,held=held)) for held in banks for j in tasks(held)}
    results = []
    for r in rows:
        private = r['model'] if stage=='workstation' else f"{r['index']:02}"
        job, score = jobs[r['name']]
        text = (folder/f'{private}.private').read_text()
        require(sha256(text.encode()).hexdigest()==r['sha256'],'Unverified answer')
        item = {k:r[k] for k in ('index','name','arm','sha256')}
        with fixture(job) as ws:
            parts,_ = render(ws,job,r['arm'])
            changes = []
            status = 'cutoff'
            if r['finish']=='stop':
                try:
                    changes = ista.parse_pair(ws,parts,text)
                    status = 'applicable'
                except ValueError:
                    status = 'format'
            if approval is None:
                print(r['index'],r['name'],r['arm'],status)
                if not changes:
                    print(project.clean(text))
                for snap,after in changes:
                    diff = unified_diff(snap.text.splitlines(),after.splitlines(),n=1,lineterm='')
                    print(project.clean('\n'.join(diff)))
                continue
            start = time.monotonic()
            result = None
            if changes:
                files = apply(ws,job,parts,changes)
                result = score(r['name'],files)
                status = 'applied'
            item.update(result=result,delivery=status,verify_ms=round(1000*(time.monotonic()-start),3))
            results.append(item)
    if approval is None:
        print('Review digest',receipt)
    else:
        print(json.dumps(results,indent=2))


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    parser.add_argument('stage',choices=('screen','confirm','trace','fresh','workstation'))
    parser.add_argument('--approve-reviewed')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as home, patch.dict('os.environ',HOME=home,USERPROFILE=home):
        review(args.folder,args.stage,args.approve_reviewed)
