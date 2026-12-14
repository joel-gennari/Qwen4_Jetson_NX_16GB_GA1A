"""Read reviewed synthetic responses locally. No execution, rendering or answer export."""
import csv
import json
from pathlib import Path
import sys
from .bench import checked, digest
from .open_tasks import jobs
from .cases import CASES, grade


def guard(root):
    if (root/'exit').read_text().strip() != '0':
        raise ValueError('Incomplete run')
    with (root/'guard.csv').open() as f:
        records=list(csv.DictReader(f))
    hot=max(float(m['max_C']) for m in records)
    ram=min(int(m['available_MiB']) for m in records)
    if hot>=75 or ram<1200:
        raise ValueError('Guard limit')
    return dict(max_C=hot,min_MiB=ram,samples=len(records))


def reviewed(root):
    limits,rows,answers = checked(root,jobs())
    review=json.loads((root/'review.private').read_text())
    order=json.loads((root/'order.private').read_text())
    packet=json.loads((root/'masked.private').read_text())
    ids=list(range(len(rows)))
    if sorted(order)!=ids or sorted(r['number'] for r in review)!=ids:
        raise ValueError('Duplicate or missing review')
    for item in review:
        i=item['number']
        index=order[i]
        bits=item['bits']
        if packet[i]['response']!=answers[index] or len(bits)!=4 or set(bits)-set('01'):
            raise ValueError('Check grading')
        rows[index].update(bits=bits,passed=bits=='1111' and rows[index]['finish']=='stop')
    return dict(guard=limits,rows=rows)


def recheck(root):
    rows,answers=[[json.loads(line) for line in (root/name).read_text().splitlines()]
                  for name in ('rows.jsonl','answers.private')]
    questions=json.loads((root/'jobs.json').read_text())
    if not len(rows)==len(answers)==len(questions)==4:
        raise ValueError('Incomplete repeat')
    for row,text,question in zip(rows,answers,questions):
        case=next(c for c in CASES if c['id']==row['id'])
        mode='auto' if question['question']==case['question'] else 'manual'
        prefix='/'+case['skill']+' ' if mode=='manual' else ''
        if question['question']!=prefix+case['question'] or row['answer_sha256']!=digest(text):
            raise ValueError('Mismatched repeat')
        row.update(mode=mode,failures=grade(case,text) if row['finish']=='stop' else ['no_answer'])
    if len({(x['id'],x['mode']) for x in rows})!=4:
        raise ValueError('Duplicate repeat')
    return dict(guard=guard(root),rows=rows)


if __name__=='__main__':
    root=Path(sys.argv[2])
    if sys.argv[1]=='guards':
        data={name:guard(root/name) for name in sys.argv[3:]}
    else:
        data={'open':reviewed,'recheck':recheck}[sys.argv[1]](root)
    print(json.dumps(data,indent=2))
