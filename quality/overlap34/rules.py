"""For the recorded study only, after reading the four proposed rules privately."""
import json
import sys
from pathlib import Path


def rules(folder):
    rows = map(json.loads, (folder/'rows.jsonl').read_text().splitlines())
    text = map(json.loads, (folder/'plans.private').read_text().splitlines())
    result = {}
    for info, visible in zip(rows, text, strict=True):
        if info['planner'] == 'early' and info['name'] in ('pack', 'badge', 'tally', 'credit'):
            if not info.get('proposed'):
                raise ValueError('Missing decision')
            question, proposal = visible.split('Ask: ', 1)[1].split('| Assume:')
            result[info['name']] = dict(plan=dict(ask=question.strip(), assumption=proposal.strip()), option=1)
    if len(result) != 4:
        raise ValueError('Inspect decisions first')
    return result


if __name__ == '__main__':
    print(json.dumps(rules(Path(sys.argv[1]))))
