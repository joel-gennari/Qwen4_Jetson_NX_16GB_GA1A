"""Cold independent requests under the same guarded owner lease."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from ga1a_os import headless
import peer
import trial


def workload(model, out):
    rows = json.loads((out/'requests.json').read_text())
    joint = all(row['arm'] in ('joint','complete','functions') for row in rows)
    trial.require(model.can_repair and len(rows) in ((4,18) if joint else (24,)),
                  'Wrong profile or incomplete inputs')
    for index, row in enumerate(rows):
        prompt = row.pop('prompt')
        trial.require(sha256(prompt.encode()).hexdigest() == row['prompt_sha256'], 'Prompt changed')
        answer = trial.ask(model, [trial.user(prompt)], out/f'{index:02}.private',
                           penalty=row['penalty'])
        trial.record(dict(index=index, **row, **answer))
        trial.require(answer['tokens'] <= 2048, 'Outside tested short path')
    return len(rows)


if __name__ == '__main__':
    out = Path(sys.argv[1])
    router = (peer.ROOT/peer.REPAIR_ROUTER, peer.REPAIR_SHA)
    trial.record(dict(router=peer.REPAIR_SHA))
    with peer.pause_owner(headless) as (folder, check):
        label = {24:'paired',18:'joint',4:'confirm'}[len(json.loads((out/'requests.json').read_text()))]
        stats = trial.launch(folder,check,out,label,512,2,workload,router)
        trial.require(stats['saves'] == stats['restores'] == 0, 'Unexpected snapshots')
    trial.record(dict(restored=True))
