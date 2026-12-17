"""Reuse both monitored Round 108 model loads with one frozen repair schedule."""
from pathlib import Path
import json
import sys
from jetson.ista96.bundle import manifest
from jetson.ista97.bundle import replace
from quality.ista108 import bundle as previous
from quality.ista110.plan import digest, resolve, schedule, signature

HERE = Path(__file__).resolve().parent


def freeze(stage):
    cases, arms = resolve(stage)
    extra={}
    if stage=='dev':
        from quality.ista110.repairs import HOLDOUT
        extra['reserved']=signature(HOLDOUT)
    if stage=='evidence':
        from quality.ista115.evidence import PROBES
        extra['probes']=digest(json.dumps(PROBES))
    if stage=='branch':
        from quality.ista114.repairs import PROBES
        extra['probes']=digest(json.dumps(PROBES))
    return dict(**extra,arms=list(arms), prompts=digest(json.dumps(schedule(cases,arms))),
                bank=signature(cases), unit=sum(len(c.checks) for c in cases),
                caller=sum(len(c.caller_checks) for c in cases))


def verified(stage):
    expected = json.loads((HERE/(stage+'.json')).read_text())
    if stage=='confirm':
        dev=json.loads((HERE/'dev.json').read_text())
        if expected['bank']!=dev['reserved']:
            raise ValueError('Changed confirmation set')
    if freeze(stage)!=expected:
        raise ValueError('Recheck study freeze')
    return resolve(stage)


def client_source():
    s=(previous.HERE/'client.py').read_text()
    s=replace(s,'Discard reasoning and free text.', 'Discard reasoning and isolate synthetic code for review.')
    return replace(s,'    print(json.dumps(row),flush=True)', '''    if job['kind']=='repair':
        row.pop('value')
        row['answer_sha256'] = sha256(answer.encode()).hexdigest()
        with log.with_suffix('.private').open('a') as private:
            print(json.dumps([job['name'], job['arm'], answer]),file=private)
    print(json.dumps(row),flush=True)''')


def build(out,stage):
    tasks = schedule(*verified(stage))
    previous.build(out)
    (out/'tasks.json').write_text(json.dumps(tasks))
    (out/'client.py').write_text(client_source())
    if stage=='confirm':
        run = out/'run'
        run.write_text(replace(run.read_text(),'arm 0 control 4 0\narm 1 tuned 4 0',
                               'arm 1 tuned 4 0\narm 0 control 4 0'))
    (out/'inputs.sha256').write_text(manifest(out,[p.name for p in out.iterdir() if p.name!='inputs.sha256']))


if __name__ == '__main__':
    build(Path(sys.argv[1]),sys.argv[2])
