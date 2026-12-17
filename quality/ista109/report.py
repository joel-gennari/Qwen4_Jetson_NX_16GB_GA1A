"""Score both arms together only after clean termination and restoration."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from ista.check import LAB
from jetson.ista99.report import guard
from quality.ista108 import report as prior
from quality.ista109 import study, bundle


def decision(a,b):
    gained = sorted(set(b['passed'])-set(a['passed']))
    lost = sorted(set(a['passed'])-set(b['passed']))
    logic = {j['name'] for j in study.schedule() if j['kind']=='logic'}
    def failures(r):
        return len(r['format_errors'])+len(r['cutoffs'])
    qualifies = (len(gained)-len(lost)>=2 and not (set(lost)-logic)
                 and failures(b)<=failures(a) and not a['signal_mismatches'] and not b['signal_mismatches'])
    return dict(gained=gained,lost=lost,qualifies_for_retest=qualifies)


def report(root):
    if any((root/name).read_text().strip()!='0' for name in ('1.exit','exit')):
        raise ValueError('Failed comparison or recovery')
    jobs = study.schedule()
    if sha256(json.dumps(jobs).encode()).hexdigest()!=bundle.SCHEDULE:
        raise ValueError('Changed prompts')
    last = LAB.parent/'lab-108/compare'
    if prior.report(last)!=json.loads((last/'summary.json').read_text()):
        raise ValueError('Changed reference')
    expected = json.loads((last/'1.json').read_text())
    cfg = json.loads((root/'1.json').read_text())
    del expected['startup_s']
    startup = cfg.pop('startup_s')
    if not 0<startup<=181 or cfg!=expected:
        raise ValueError('Runtime drift')
    rows = list(map(json.loads,(root/'1.jsonl').read_text().splitlines()))
    for r,budget in zip(rows[:2],(0,512),strict=True):
        if (r['kind']!='smoke' or r['budget']!=budget or r['value']!='7'
                or r['finish']!='stop' or r['thought']!=bool(budget)):
            raise ValueError('Smoke failure')
    for job,r in zip(jobs,rows[2:],strict=True):
        prior.check_job(job,r)
    arms = {name:prior.score([r for r in rows[2:] if r['arm']==name],study.answers())
            for name in ('guided','compact')}
    return dict(verify=guard(root/'verify.csv'),guard=guard(root/'1.csv'),startup_s=startup,
                **arms,**decision(arms['guided'],arms['compact']))


if __name__ == '__main__':
    print(json.dumps(report(Path(sys.argv[1])),indent=2))
