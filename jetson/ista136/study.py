"""A single guarded, cold comparison on the verified ISTA deployment."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from ga1a_os import headless
import peer
import trial


def workload(model, out):
    jobs = json.loads((out/'requests.json').read_text())
    trial.require(model.can_repair and model.context==32768, 'Wrong installation')
    for index,row in enumerate(jobs):
        prompt = row.pop('prompt')
        trial.require(row['prompt_sha256']==sha256(prompt.encode()).hexdigest(),'Changed prompt')
        answer = trial.ask(model,[trial.user(prompt)],out/f'{index:02}.private',penalty=0.0)
        trial.record(dict(index=index,penalty=0.0,**row,**answer))
    return len(jobs)


if __name__=='__main__':
    out = Path(sys.argv[1])
    rows = json.loads((out/'requests.json').read_text())
    label = {8:'screen',2:'fresh' if rows[0]['arm']=='trace' else 'confirm',6:'trace'}[len(rows)]
    router = (peer.ROOT/peer.REPAIR_ROUTER,peer.REPAIR_SHA)
    trial.record(dict(router=peer.REPAIR_SHA))
    with peer.pause_owner(headless) as (folder, check):
        stats = trial.launch(folder,check,out,label,512,2,workload,router)
        trial.require(stats['restores']==0,'Unexpected reuse')
    trial.record(dict(restored=True))
