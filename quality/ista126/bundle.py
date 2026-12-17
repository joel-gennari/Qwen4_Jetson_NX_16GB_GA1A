"""Replay only the previously graded specialist arm, keeping no proposals."""
import json
from pathlib import Path
import sys

from jetson.ista96.bundle import manifest
from jetson.ista97.bundle import replace
from jetson.ista125.bundle import CONTROL
from jetson.ista125.pin import RECEIPT
from quality.ista108 import bundle as original
from quality.ista110.bundle import verified, schedule


def build(out):
    tasks = [j for j in schedule(*verified('branch')) if j['arm']=='guided512']
    original.build(out)
    (out/'tasks.json').write_text(json.dumps(tasks))
    run = out/'run'
    shell = replace(run.read_text(), original.RECEIPT, RECEIPT)
    shell = replace(shell, original.PARENT+'/full', CONTROL+'/full')
    run.write_text(replace(shell, 'arm 0 control 4 0\n', ''))
    trial = out/'trial.py'
    source = replace(trial.read_text(),original.PARENT+'/full',CONTROL+'/full')
    trial.write_text(replace(source,'        record = dict(mode=mode,',r'''        dense = sorted(set(re.findall(r'ISTA_DENSE (\w+ mode=\d+)', log.read_text())))
        record = dict(mode=mode, dense=dense,'''))
    client = out/'client.py'
    client.write_text(replace(client.read_text(),'    print(json.dumps(row),flush=True)',"""    if job['kind']=='repair':
        del row['value']
        row.update(answer_sha256=sha256(answer.encode()).hexdigest(), generation_ms=t['predicted_ms'],
                   proposed=t['draft_n'], accepted=t['draft_n_accepted'])
    print(json.dumps(row),flush=True)"""))
    (out/'inputs.sha256').write_text(manifest(out,[p.name for p in out.iterdir() if p.name!='inputs.sha256']))


if __name__=='__main__':
    build(Path(sys.argv[1]))
