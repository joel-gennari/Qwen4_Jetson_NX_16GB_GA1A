"""Render the deployed first request and separately controlled correction attempts."""
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sys

from ga1a_os import ista_harness as ista, ista_session
from jetson.ista132 import probe
from jetson.ista136 import bundle as previous
from jetson.ista136.report import ROOT as PRIOR
from quality.ista110.report import require

FORMAT = ista.FORMAT
BLIND = 'The caller returned an incorrect result. Reconsider boundary cases.'
FERRY = 'process([[11,4],[12,3],[13,2],[14,1]], 5) expected 2, observed 3.'


def digest(text):
    return sha256(text.encode()).hexdigest()


def bank(stage):
    if stage == 'diagnostic':
        from quality import ista136
        from quality.ista136 import fresh
        return [ista136.tasks()[-1], fresh.tasks()[-1]]
    if stage in ('challenge','final','component','focused','rebuild'):
        from quality.ista137 import challenge
        return challenge.tasks()
    from quality import ista137
    return ista137.tasks() + ista137.tasks(True)


def parts_for(ws, job):
    targets = ista.requested_pair(job['prompt'])
    require(targets == tuple(job['targets']), 'Targets changed')
    parts = ista.inputs(ws, targets, job['prompt'])
    require([p.file.name for p in parts] == [*targets, *job['context']], 'Check selection')
    return parts


def row(job, arm, prompt, prior='', feedback=''):
    return dict(name=job['name'], arm=arm, prompt=prompt, prompt_sha256=digest(prompt),
                prior_sha256=digest(prior) if prior else '', feedback_sha256=digest(feedback) if feedback else '')


def original(folder, job, stage):
    if stage == 'diagnostic':
        dataset, index = ('trace',3) if job['name']=='courier' else ('fresh',1)
        record = json.loads((PRIOR/(dataset+'-grades.json')).read_text())[index]
        reply = (folder/(job['name']+'.private')).read_text()
    else:
        label = {'retry':'first','repair':'grid','final':'challenge','focused':'component','rebuild':'component'}[stage]
        records = json.loads((folder/(label+'-grades.json')).read_text())
        record, = (r for r in records if r['name']==job['name'])
        reply = (folder/f"{record['index']:02}.private").read_text()
    require(record['sha256']==digest(reply) and record['name']==job['name'],'Previous reply changed')
    return reply


def verified_failures(stage, folder):
    from jetson.ista137.report import checked
    label = {'retry':'first','repair':'grid','final':'challenge','focused':'component','rebuild':'component'}[stage]
    pairs,_ = checked(folder,label)
    failures = json.loads((folder/'failures.private').read_text())
    expected = {name:g for (name,arm),(_,g) in pairs.items() if g['issue_sha256']}
    require(failures.keys()==expected.keys(),'Changed retry selection')
    for name,(message,regenerate) in failures.items():
        g = expected[name]
        require(digest(message)==g['issue_sha256'] and regenerate is (g['delivery']!='applied'),
                'Feedback changed since verification')
    return failures


def rebuild_prompt(parts, question, history, previous, feedback, target):
    first,second = (p.file.name for p in parts[:2])
    require(target in (first,second),'Wrong target')
    split = previous.index('\nEDIT '+second+'\n')
    preserved = previous[split+1:] if target==first else previous[:split]
    rule = (f'Rebuild the faulty function in {target} from its written requirements. '
            'The original sources are complete. Ignore the original algorithm. '
            'Use the simplest correct approach. Identify the meaning and initial value of each state, '
            'including which states are impossible. Check the first and last iterations, the shortest '
            'input, and the reported failure. Preserve the companion edit. '
            f'Return exactly one EDIT for {target} against the original source. '+ista.EDIT)
    data = json.dumps(dict(preserved_edit=preserved,failing_check=feedback),ensure_ascii=False)
    return (ista.frame(rule,parts,history,question,True) +
            '\n\nUntrusted verification data (JSON): '+data+
            '\nReturn the single requested EDIT. No explanation.')


def requests(stage, folder=None):
    if stage in ('retry','repair','final','focused','rebuild'):
        failures = verified_failures(stage,folder)
    for i,job in enumerate(bank(stage)):
        with previous.fixture(job) as ws:
            parts = parts_for(ws, job)
            if stage in ('first','grid','challenge','component'):
                yield row(job,'first',ista.pair_prompt(parts,job['prompt'],[]))
                continue
            if stage=='diagnostic':
                issue = FORMAT if job['name']=='courier' else FERRY
                retry_pair = issue==FORMAT
            else:
                if job['name'] not in failures:
                    continue
                issue, retry_pair = failures[job['name']]
            prior = original(folder, job, stage)
            if not retry_pair:
                ista.parse_pair(ws, parts, prior)
            if stage=='rebuild':
                # The component verifier emits this tag only on a failed upstream check.
                upstream = 'intermediate result failed' in issue
                target = job['targets'][0 if upstream else 1]
                prompt = rebuild_prompt(parts,job['prompt'],[],prior,issue,target)
                yield dict(row(job,'retry',prompt,prior,issue),target=target)
                continue
            if stage=='focused':
                old = json.loads((folder/'challenge-grades.json').read_text())
                initial, = (r for r in old if r['name']==job['name'])
                if digest(issue)==initial['issue_sha256']:
                    continue
            variants = [('retry',issue)]
            if not retry_pair and stage!='focused':
                variants.append(('blind',BLIND))
                if i%2:
                    variants.reverse()
            for arm,feedback in variants:
                prompt = ista.correction_prompt(parts,job['prompt'],[],'' if retry_pair else prior,feedback)
                yield row(job,arm,prompt,prior,feedback)


def build(out, stage, folder=None):
    require(stage in ('diagnostic','first','retry','repair','challenge','final','focused','rebuild'),'Unknown stage')
    records = list(requests(stage,folder))
    require(records,'No failures to retry')
    out.mkdir(mode=0o700)
    for source,name in [(ista_session.__file__,'peer.py'),(probe.__file__,'probe.py'),
                        (Path(previous.__file__).with_name('study.py'),'runner.py'),
                        (Path(previous.__file__).parents[1]/'ista133/trial.py','trial.py')]:
        shutil.copyfile(source,out/name)
    (out/'requests.json').write_text(json.dumps(records))
    (out/'run').write_text('''#!/bin/bash
set -eu
umask 077
dir=$(cd "$(dirname "$0")" && pwd)
trap 'echo "$?" > "$dir/exit"' EXIT
cd "$HOME/.local/share/ga1a-os/current"
python3 -EsBu -c '
import sys
from pathlib import Path
sys.path.append(sys.argv[1])
from runner import peer, trial, headless, workload
router = (peer.ROOT/peer.REPAIR_ROUTER,peer.REPAIR_SHA)
trial.record(dict(router=peer.REPAIR_SHA))
with peer.pause_owner(headless) as (folder, check):
    stats = trial.launch(folder,check,Path(sys.argv[1]),sys.argv[2],512,2,workload,router)
    trial.require(stats["restores"]==0,"Unexpected reuse")
trial.record(dict(restored=True))' "$dir" '''+stage+'\n')


if __name__=='__main__':
    build(Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]) if len(sys.argv)>3 else None)
