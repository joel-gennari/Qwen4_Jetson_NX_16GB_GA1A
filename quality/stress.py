"""Post hoc stress test of the same six answers, without further inference."""
from pathlib import Path
import hashlib
import json
import sys
from compare import tasks
from grade import grade
import game_more
import stock_more

def main(path):
    rows=list(map(json.loads,path.read_text().splitlines()))
    assert len(rows)==6
    for name,prompt,_ in tasks:
        cases=stock_more.cases() if name=='allocate' else game_more.cases(name)
        assert len(cases)==120
        digest=hashlib.sha256(json.dumps(cases,sort_keys=True).encode()).hexdigest()
        for mode in ('off','on'):
            row,=[r for r in rows if r['task']==name and r['mode']==mode]
            assert row['prompt_sha256']==hashlib.sha256(prompt.encode()).hexdigest()
            outcomes=grade(name,row['answer'],cases,collections_check=True)
            print(json.dumps(dict(task=name,mode=mode,sha256=digest,passed=outcomes.count('pass'),
                                  total=len(cases),outcomes=outcomes)))
if __name__=='__main__': main(Path(sys.argv[1]))
