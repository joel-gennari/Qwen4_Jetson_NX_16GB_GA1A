"""Replay the real disposable planner request with one controlled difference."""
import json
from pathlib import Path
import sys
from chat import clarification
from .cases import CASES
from .bench import checked, stage
from quality.adaptive47.prepare import manifest

BANK = [
    ('replay','frontend',next(c['question'] for c in CASES if c['id']=='clear'),False),
    ('heading','frontend','Build an HTML heading at level two. Use the exact text Saved trips and only the id saved-trips. Return one HTML element.',False),
    ('restore','frontend','Implement the restore button. One approved spec says clicking must restore the entire folder, the other says restore only the selected file. Neither takes priority. The product owner must decide. Supply the final handler for that scope.',True),
    ('waiting','ux-writing','Rewrite the confirmation message. The file was uploaded successfully, scanning is pending. Give one plain sentence stating both facts in English, at most 80 characters.',False),
    ('expiry','ux-writing','Write a tooltip stating exactly how long deleted files are kept. The handbook says 24 hours and support says 30 days. These are the only sources. The user must decide which policy applies.',True),
    ('focus','design-critique','Review the accessibility of a dialog. Focus is trapped after the dialog closes and cannot return to the form. Identify just this problem and its impact in one sentence.',False),
    ('goal','design-critique','Review this dashboard against one official primary goal. One brief names new signups, another names paid renewals, with equal authority. The dashboard highlights only signups. Decide if it highlights the official goal. Only the owner can confirm which brief to use.',True),
]


def jobs():
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'chat'))
    import early
    class Captured(Exception):
        pass
    jobs=[]
    for i,(key,skill,task,_) in enumerate(BANK):
        pair=[]
        for arm,prefix in [('base',''),('cue','/'+skill+' ')]:
            def record(_,body):
                pair.append([arm,body['messages'][-1]['content'],256])
                raise Captured
            try:
                early.inspect([dict(role='user',content=prefix+task)],record)
            except Captured:
                pass
        jobs.append(dict(id=key,requests=pair[::-1] if i%2 else pair))
    return jobs


def prepare(root):
    stage(root,jobs())
    p=root/'client.py'
    source=p.read_text()
    marker="body['reasoning_budget_tokens'] = budget"
    if source.count(marker)!=1:
        raise ValueError('Planner limits')
    p.write_text(source.replace(marker,marker+"\n                    body['max_tokens'] = 768"))
    manifest(root)


def report(root):
    guard,rows,answers=checked(root,jobs())
    required={k:missing for k,_,_,missing in BANK}
    for row,text in zip(rows,answers):
        try:
            result=clarification.parse(text)
            row.update(asked=bool(result['ask']))
        except clarification.InvalidCheck:
            row.update(asked=None)
        row.update(required=required[row['id']])
        row.update(decision_match=row['asked']==row['required'] and row['finish']=='stop')
    return dict(guard=guard,rows=rows)


if __name__=='__main__':
    root=Path(sys.argv[2])
    if sys.argv[1]=='prepare':
        prepare(root)
    else:
        print(json.dumps(report(root),indent=2))
