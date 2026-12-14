"""Regression gate for the winning frontend prompt. Require all six existing passes."""
import json
from pathlib import Path
import sys
from chat.specialists import select
from .bench import CASES, grade, checked, stage
from .candidate import revised


def jobs():
    rows=[]
    for case in CASES:
        if case['skill']!='frontend':
            continue
        text=case['question']
        route=select(text)
        if not route or route['guidance']!=revised('frontend'):
            raise ValueError('Missed frontend or different instructions')
        rows.append(dict(id=case['id'],requests=[['revised',text+'\n\n'+route['guidance'],512]]))
    return rows


if __name__=='__main__':
    root=Path(sys.argv[2])
    if sys.argv[1]=='prepare':
        stage(root,jobs())
    else:
        guard,rows,answers=checked(root,jobs())
        for row,answer in zip(rows,answers):
            case=next(c for c in CASES if c['id']==row['id'])
            row['failures']=grade(case,answer)
            row['passed']=not row['failures'] and row['finish']=='stop'
        print(json.dumps(dict(guard=guard,rows=rows),indent=2))
