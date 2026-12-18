"""New long coding traces. Never send the expected answers with the prompts."""
from hashlib import sha256


def cases():
    # The helper and caller are separated by unrelated, valid constants.
    rows = [
        ('parcel', 120, 'def rate(n):\n    return 5 if n < 4 else 8',
         'def total(n):\n    return n * rate(n) + 2', 'total', (3,4,5)),
        ('pages', 160, 'def blocks(n):\n    return (n + 3) // 4',
         'def bytes_for(n):\n    return 10 * blocks(n) + 1', 'bytes_for', (8,9,5)),
        ('refund', 220, 'def net(n):\n    return max(0, n - 3)',
         'def refund(n):\n    return net(n) * 2 + 7', 'refund', (6,2,8)),
    ]
    result = []
    for name,n,helper,caller,fn,(a,b,c) in rows:
        def padding(prefix):
            return ''.join(f'{prefix}_{i:05d} = {100+i}\n' for i in range(n))
        prefix = ('Trace the following Python module. Reply with only the decimal integer printed.\n'
                  +helper+'\n'+padding('limit')+caller+'\n'+padding('weight')+'print('+fn+'(')
        result.append(dict(name=name, fresh=prefix+str(a)+'))', edit=prefix+str(b)+'))',
                           follow=f'Using that same module, what does print({fn}({c})) print? Reply only with the decimal integer.'))
    return result


def expected():
    values = {'parcel':(17,34,42), 'pages':(21,31,21), 'refund':(13,7,17)}
    return {(name,kind):sha256(str(value).encode()).hexdigest()
            for name,row in values.items() for kind,value in zip(('fresh','edit','follow'),row,strict=True)}
