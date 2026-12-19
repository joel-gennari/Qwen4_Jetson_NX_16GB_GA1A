"""Review synthetic proposals, then grade the same bytes with the restricted Mac grader."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import tempfile
from unittest.mock import patch

from ga1a_os import ista_harness, project
from jetson.ista133.grade import cases, check
from jetson.ista136.bundle import fixture, render
from jetson.ista136.review import apply
from jetson.ista144.bank import bank, verified
from quality.ista136 import _grade


def pair(name, text, finish, record=None):
    if finish != 'stop':
        return dict(delivery='cutoff', solved=False)
    record = record or bank()[name]
    job = record[1]
    with fixture(job) as ws:
        parts,_ = render(ws,job,'trace')
        try:
            changes = ista_harness.parse_pair(ws,parts,text)
        except ValueError:
            return dict(delivery='format',solved=False)
        files = apply(ws,job,parts,changes)
        return dict(delivery='applied', **_grade(record,files))


def review(folder, block, k, approval=None):
    jobs = verified()[block]
    rows = [r for r in map(json.loads,(folder/'events').read_text().splitlines())
            if r.get('block')==block and r.get('k')==k and 'name' in r]
    receipt = sha256(json.dumps(rows,sort_keys=True).encode()).hexdigest()
    if approval is not None and receipt!=approval:
        raise ValueError('Review changed')
    known = cases()
    results = []
    for job,row in zip(jobs,rows,strict=True):
        name = job['name']
        text = (folder/f'{block}-{k}'/(name+'.private')).read_text()
        if row['name']!=name or sha256(text.encode()).hexdigest()!=row['sha256']:
            raise ValueError('Answer mismatch')
        if approval is None:
            print(name,row['sha256'][:12],row['finish'])
            print(project.clean(text))
            continue
        if name in known:
            grade = check(known[name],dict(answer=text,finish=row['finish']),islower_check=True)
        else:
            grade = pair(name,text,row['finish'])
        results.append(dict(name=name,sha256=row['sha256'],**grade))
    if approval is None:
        print('Review digest',receipt)
    else:
        print(json.dumps(results,indent=2))


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('folder',type=Path)
    parser.add_argument('block',type=int,choices=range(3))
    parser.add_argument('k',type=int,choices=(32,64))
    parser.add_argument('--reviewed')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as home, patch.dict(os.environ,HOME=home,USERPROFILE=home):
        review(args.folder,args.block,args.k,args.reviewed)
