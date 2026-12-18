"""Offline binding, inspection and restricted grading. No helper tests leave the Mac."""
import argparse
import ast
from hashlib import sha256
import json
from pathlib import Path

from quality.ista110.bundle import verified
from quality.ista131.bundle import STAGES, tasks
from quality.repair62.evaluate import check
from quality.response_format import function


def cases():
    return {case.id:case for _,stage in STAGES for case in verified(stage)[0]}


def review(root, grade=False, *, jobs=None, bank=None):
    if jobs is None:
        jobs = tasks()
    if bank is None:
        bank = cases()
    results = []
    rows = [json.loads(line) for line in (root/'records.jsonl').read_text().splitlines()]
    for job,row in zip(jobs,rows,strict=True):
        name = job['name']
        text = (root/(name+'.private')).read_text()
        if (row['name'] != name or row['finish'] not in ('stop','length')
                or sha256(text.encode()).hexdigest()!=row['sha256']):
            raise ValueError('Unbound answer')
        case = bank[name]
        if grade:
            result = check(case, dict(answer=text,finish=row['finish']),islower_check=True)
            results.append(dict(name=name,sha256=row['sha256'],**result))
        else:
            label,src = function(text,case.name,case.args)
            print(name,row['finish'],label)
            if src and row['finish']=='stop':
                print(ast.unparse(ast.parse(src)))
    if grade:
        if not jobs or len(results)!=len(jobs):
            raise ValueError('Missing cases')
        print(json.dumps(results,indent=2))


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    parser.add_argument('--grade-reviewed',action='store_true')
    args = parser.parse_args()
    review(args.root,args.grade_reviewed)
