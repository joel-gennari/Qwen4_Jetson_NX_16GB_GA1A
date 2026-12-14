"""Experimental offline builder and scorer for one domain choice per task."""
import json
import sys
from pathlib import Path
from collections import Counter
from . import modelcheck as previous
from .selector import BANK, OPTIONS, prepare as scaffold, manifest
from .bench import digest
from .collect import guard
from chat.specialists import select

INSTRUCTION = """Classify only the work the user wants delivered. Do not solve the request.
First check for multiple distinct deliverables. If they want BOTH feedback and implementation, BOTH wording and layout, or any two different kinds of work, return G. A constraint on one deliverable is not a second deliverable.
G = mixed, ambiguous, non-UI work or other programming.
W = only write or revise words that users see in the interface.
F = only implement or change a visible interface or its interactions.
C = only evaluate an interface or identify design or usability problems.
When unsure return G. Reply with exactly one uppercase letter.
Request: """


def tasks():
    return [('dev',*x) for x in previous.DATA]+[('fresh',*s.split(' ',1))
                for s in (BANK/'final.txt').read_text().splitlines()]


def jobs():
    return [dict(id=i+1,requests=[['domain',INSTRUCTION+text,0]])
            for i,(_,_,text) in enumerate(tasks())]


def prepare(root):
    scaffold(root)
    (root/'jobs.json').write_text(json.dumps(jobs(),indent=2))
    manifest(root)


def report(root):
    limits=guard(root)
    rows,answers=[[json.loads(s) for s in (root/name).read_text().splitlines()]
                  for name in ('rows.jsonl','answers.private')]
    if not len(rows)==len(tasks())==len(answers):
        raise ValueError('Missing data')
    for i,(row,answer,(bank,label,prompt)) in enumerate(zip(rows,answers,tasks())):
        if (row['id']!=i+1 or row['prompt_sha256']!=digest(INSTRUCTION+prompt)
            or row['answer_sha256']!=digest(answer) or row['thought'] or row['cache_n']
            or row['route']!='coding' or row['arm']!='domain'):
            raise ValueError('Unexpected telemetry')
        pick=answer.strip() if row['finish']=='stop' and answer.strip() in OPTIONS else '?'
        row.update(split=bank,expect=label,model=pick,
                   local=previous.CODES.get((select(prompt) or {}).get('key'),'G'))
    summary={}
    for split in ('dev','fresh'):
        group=[r for r in rows if r['split']==split]
        summary[split]={}
        for arm in ('local','model'):
            correct=Counter(r['expect'] for r in group if r['expect'].replace('X','G')==r[arm])
            extra=sum(r['expect'] in 'XG' and r[arm] in 'CFW' for r in group)
            summary[split][arm]=dict(correct=sum(correct.values()),by_class=correct,
                                     unnecessary=extra,invalid=sum(r[arm]=='?' for r in group))
    return dict(guard=limits,summary=summary,rows=rows)


if __name__ == '__main__':
    root=Path(sys.argv[2])
    if sys.argv[1]=='prepare':
        prepare(root)
    else:
        print(json.dumps(report(root),indent=2))
