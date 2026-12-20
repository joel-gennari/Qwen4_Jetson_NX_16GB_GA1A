"""Review only new answers. Require approval of the exact outstanding set."""
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

from ga1a_os.project import clean
from jetson.ista133.grade import cases, check
from jetson.ista144.review import pair
from jetson.ista144.report import ROOT


def known():
    old = json.loads((ROOT/'comparison.json').read_text())
    other = json.loads((ROOT.parent/'lab-145/comparison.json').read_text())
    grades = [g for b in old['blocks'].values() for g in b['grades']]
    return {(g['name'],g['sha256']):g['solved'] for g in grades+other['additional']}


def review(folder, approval=None):
    path = folder/'grades.json'
    grades = json.loads(path.read_text()) if path.exists() else []
    seen = set(known()) | {(g['name'],g['sha256']) for g in grades}
    todo = {}
    for r in map(json.loads,(folder/'events').read_text().splitlines()):
        if 'name' not in r:
            continue
        name = r['name']
        text = (folder/f"{r['block']}-{r['arm']}"/(name+'.private')).read_text()
        key = name,sha256(text.encode()).hexdigest()
        if key[1]!=r['sha256'] or r['finish']!='stop':
            raise ValueError('Delivery')
        if key not in seen:
            todo[key] = text
    digest = sha256(json.dumps(list(todo)).encode()).hexdigest()
    if approval is None:
        for (name,_),text in todo.items():
            print(name,clean(text))
        print(digest)
        return
    if approval!=digest:
        raise ValueError('Changed answers')
    bank = cases()
    for (name,h),text in todo.items():
        if name in bank:
            grade = check(bank[name],dict(answer=text,finish='stop'),islower_check=True)
        else:
            grade = pair(name,text,'stop')
        print(name,grade['solved'])
        grades.append(dict(name=name,sha256=h,**grade))
    path.write_text(json.dumps(grades))


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as home, patch.dict(os.environ, HOME=home,USERPROFILE=home):
        review(Path(sys.argv[1]),*sys.argv[2:])
