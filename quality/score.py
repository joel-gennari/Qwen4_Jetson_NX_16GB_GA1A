"""Explicit local scoring for the six synthetic benchmark functions only."""
from compare import tasks
from grade import grade
import json,hashlib,sys
from pathlib import Path

def score(path,collections_check=False):
    by_name={name:(prompt,cases) for name,prompt,cases in tasks}
    rows=list(map(json.loads,path.read_text().splitlines()))
    assert len(rows)==6 and {(r['task'],r['mode']) for r in rows}=={(n,m) for n in by_name for m in ('off','on')}
    for row in rows:
        name=row['task']
        prompt,cases=by_name[name]
        assert row['prompt_sha256']==hashlib.sha256(prompt.encode()).hexdigest()
        if row['finish']!='stop': results=['truncated']*len(cases)
        else: results=grade(name,row.pop('answer'),cases,collections_check=collections_check)
        row.pop('answer',None)
        row.update(passed=results.count('pass'),total=len(results),results=results)
        print(json.dumps(row))

if __name__=='__main__': score(Path(sys.argv[1]),sys.argv[2:]==['--collections-check'])
