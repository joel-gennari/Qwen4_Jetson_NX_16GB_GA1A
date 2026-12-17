"""Use the same ISTA runtime with a new paired question set only."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from jetson.ista96.bundle import manifest
from jetson.ista97.bundle import replace
from quality.ista108 import bundle as prior
from quality.ista109.study import schedule

SCHEDULE='da7c09c2d10c40b89995cdf96c1f27af933106dc5e2ee015b9735399ee755f8d'


def build(out):
    prior.build(out)
    task = json.dumps(schedule())
    if sha256(task.encode()).hexdigest()!=SCHEDULE:
        raise ValueError('Prompt drift')
    (out/'tasks.json').write_text(task)
    run = out/'run'
    run.write_text(replace(run.read_text(),'arm 0 control 4 0\n',''))
    (out/'inputs.sha256').write_text(manifest(out,[p.name for p in out.iterdir() if p.name!='inputs.sha256']))


if __name__=='__main__':
    build(Path(sys.argv[1]))
