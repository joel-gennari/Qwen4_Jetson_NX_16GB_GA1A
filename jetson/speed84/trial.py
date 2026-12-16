"""One arm. Only retain hashes, counters and the result of each scored choice."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

import compare
import pair


def measure(log, jobs):
    from bench import generate
    pair.measure(log, jobs)
    text = log.read_bytes()
    marker = b'GA1A_GROUP84 rows=4'
    modes = set(re.findall(rb'GA1A_DOWN72 ([a-z]+) mode=([0-9]+)', text))
    if (marker in text) != (arm == 'B') or modes != {(b'xs',b'4'),(b'xxs',b'5'),(b's',b'4')}:
        raise ValueError('Unexpected dispatch')
    task, expected = spec['callers'][index//2]
    prompt = 'Review this Python edit. ' + task + ' Which change preserves the specified behaviour? Reply only A or B.'
    result = generate(18094, ('caller', prompt, spec.get("caller_limit", 16), expected), 0)
    if result['timings']['cache_n']:
        raise ValueError('Unexpected cache reuse')
    result['sha256'] = sha256(result.pop('answer').encode()).hexdigest()
    result['candidate_dispatch'] = marker in text
    (log.parent/f'{index}.caller.json').write_text(json.dumps(result)+'\n')


if __name__ == '__main__':
    out = Path(sys.argv[1]).resolve()
    index = int(sys.argv[2])
    spec = json.loads(Path(__file__).with_name('tasks.json').read_text())
    order = [(a, spec['jobs'][i//2]) for i, a in enumerate('ABBAAB')]
    arm = order[index][0]
    compare.trial(out,index,schedule=order,libraries=dict(A='down72/full',B=spec['gpu']+'/full'),
                  measure=measure,depth=4,template=compare.ROOT/'contracts16/contract.jinja')
