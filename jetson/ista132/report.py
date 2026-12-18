"""Validate the capacity evidence without retaining text, private functions or logs."""
from hashlib import sha256
import json
from pathlib import Path

from jetson.ista132.probe import capacity
from quality.ista131.report import originals

ROOT = Path(__file__).resolve().parents[2]/'results/2026-12-18/lab-132'


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def validate(rows, grade):
    expected = [('base',2), ('base',4), ('base',8), ('mapped',8),
                ('mapped-cold',8), ('mapped-cold',16), ('mapped-cold',32)]
    original = originals()[0][0]['answer_sha256']
    require(grade['example'] and grade['solved'] and grade['unit']=={'pass':288}
            and grade['caller']=={'pass':95}, 'Unverified repair')
    for row, (name,k) in zip(rows, expected, strict=True):
        require((row.get('profile','base'),row['k'])==(name,k), 'Unexpected schedule')
        require(row['min_mib']>=1300 and 0<row['max_c']<75 and row['samples']>0, 'Guard')
        repair = row['repair']
        require(repair['prompt']==390 and repair['match']==(name=='base'), 'Wrong control')
        for key in ('repair','BLUE','GOLD'):
            result = row[key]
            require(result['complete'] and result['thought'] and result['generated']>0, 'Delivery')
            require(0<result['prefill_ms']<1000*result['seconds'], 'Timing')
            if key != 'repair':
                slack = (k-1)*1024-result['prompt']
                require(8<=slack<=48 and result['match'], 'Near-limit recall')
                if 'sha256' in result:
                    digest = sha256(('RED JADE '+key).encode()).hexdigest()
                    require(result['sha256']==digest, 'Wrong code')
        if name != 'base':
            require(capacity(row), 'Dispatch, scheduler or recall')
        if name=='mapped-cold':
            require(row['capacity'] and repair['sha256']==grade['sha256']!=original, 'Detached grade')
        require(row['passed']==repair['match'], 'Hash gate')
        print(name, k, row['BLUE']['prompt'], row['BLUE']['seconds'], row['GOLD']['seconds'],
              row['min_mib'], row['max_c'])


if __name__ == '__main__':
    data = json.loads((ROOT/'capacity.json').read_text())
    validate(data['trials'], data['reviewed_repair'])
