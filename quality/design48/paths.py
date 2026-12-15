"""Stage only the synthetic questions, helper imports and guard, without answers."""
from pathlib import Path
import json
import shutil
import sys
from chat.jetson_chat import FILES
from quality.adaptive47.prepare import stage, manifest
from .cases import CASES, grade
from .bench import digest


def jobs():
    tasks = [c for c in CASES if c['id'] in ('quiet','voucher','clear')]
    return [dict(id=c['id'], question=c['question'], skill=c['skill'],path=path)
            for path in ('browser','cline','system','bypass') for c in tasks
            if path!='bypass' or c['id']=='clear'] + [dict(id='payment', question=next(
                c['question'] for c in CASES if c['id']=='payment'), skill='ux-writing', path='browser')]


def prepare(root):
    stage(root, jobs())
    for name in FILES+['chat/editor.py','chat/request_usage.py','chat/cline_review.py']:
        if name.endswith('.py'):
            (root/name).parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(name,root/name)
    shutil.copyfile(Path(__file__).with_name('path_client.py'),root/'client.py')
    manifest(root)


def report(root):
    if (root/'exit').read_text().strip() != '0':
        raise ValueError('Incomplete')
    rows, answers = [[json.loads(s) for s in (root/name).read_text().splitlines()]
                     for name in ('rows.jsonl','answers.private')]
    if not len(rows)==len(answers)==len(jobs()):
        raise ValueError('Missing data')
    for job,row,text in zip(jobs(),rows,answers):
        if any(job[k]!=row[k] for k in ('id','path','skill')) or digest(text)!=row['answer_sha256']:
            raise ValueError('Path mismatch')
        row['failures'] = grade(next(c for c in CASES if c['id']==job['id']),text)
    return rows


if __name__ == '__main__':
    root = Path(sys.argv[2])
    if sys.argv[1]=='prepare':
        prepare(root)
    else:
        print(json.dumps(report(root),indent=2))
