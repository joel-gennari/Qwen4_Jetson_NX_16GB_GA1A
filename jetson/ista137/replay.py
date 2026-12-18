"""Replay only the two reviewed ferry proposals through the real workstation on disposable files."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sys
import tempfile
from unittest.mock import Mock, patch

from ga1a_os.desktop import Session
from jetson.ista136.bundle import fixture
from jetson.ista137 import bundle, report
from quality.ista110.report import require


def replay(prior, diagnostic, after_save):
    job = bundle.bank('diagnostic')[-1]
    before = bundle.original(prior,job,'diagnostic')
    rows,_ = report.checked(report.ROOT,'diagnostic')
    row,grade = rows['ferry','retry']
    reply = (diagnostic/'02.private').read_text()
    require(report.passed(grade) and bundle.digest(reply)==row['sha256'],'Expected reviewed correction')
    first = report.records(bundle.PRIOR,'fresh')[3]
    requests = []
    def send(op, data):
        if op=='model':
            return data
        if op=='status':
            return
        prompt, mode = data
        require(op=='pair' and mode=='short','Unexpected inference')
        requests.append(bundle.digest(prompt))
        return (before,reply)[len(requests)-1]
    link = Mock(live=False,pending=None,prefix=True,paired=True)
    link.request.side_effect = send
    answers = ['y']*6 if after_save else ['y','y','f',bundle.FERRY,'y','y','y']
    with fixture(job) as ws, redirect_stdout(StringIO()), patch('builtins.input',side_effect=answers):
        session = Session(ws,link,Mock(),False)
        session.turn('/model ista32')
        session.turn(job['prompt'])
        if after_save:
            saved = ws.read(job['targets'][0])
            session.turn('/pair-fix '+bundle.FERRY)
            ws.check(saved)
        require(requests==[first['prompt_sha256'],row['prompt_sha256']],'Different correction prompts')
        for key,value in job['files'].items():
            if key not in job['targets']:
                require((ws.root/key).read_text()==value,'Changed supporting input')
        return tuple(ws.read(name).digest for name in job['targets'])


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as home, patch.dict('os.environ',HOME=home,USERPROFILE=home):
        prior, diagnostic = map(Path,sys.argv[1:])
        require(replay(prior,diagnostic,True)==replay(prior,diagnostic,False),'Different saves')
        print('Both supervised correction paths reproduced the reviewed ferry patch.')
