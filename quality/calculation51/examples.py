"""Synthetic development fixtures. Keep this file off the inference machine."""

EXAMPLES = [
    ('Read every fourth character of qrmocpvtaxuhekysiw, beginning with the fifth. '
     'Return only the selected letters in order, joined without spaces.',
     dict(op='stride', text='T1', first=5, step=4), 'caei'),
    ('For mmzzzmzzzzzmmzzmm give the length of each consecutive run of z, '
     'in order. Return only comma-separated integers.',
     dict(op='runs', text='T1', char='z'), '3,5,2'),
    ('A circular necklace has bead weights 2, 3, 7, 7, 2, 5, 7, 3, 7 in order. '
     'How many different unordered sets of three bead positions sum to 16 without '
     'selecting any two adjacent beads? Return only an integer.',
     dict(op='subsets', values='V1', size=3, sum=16, spacing='cycle'), '5'),
    ('Delivery times from each row location to R S T U respectively are\n'
     'R 0 5 7 12\nS 8 0 3 1\nT 2 5 0 8\nU 4 7 3 0\n'
     'What is the minimum round-trip time from R visiting each of S, T and U once? '
     'Return only the number.',
     dict(op='tour', matrix='M1'), '11'),
    ('Of the five tokens K,L,M,P,Q a uniformly random pair is hidden. Independently '
     'a scanner chooses one of KPLQ, PLQK or LKQP with equal probabilities and '
     'reports the first two unhidden tokens it encounters. Given it shows P then L, '
     'what is the conditional probability that K is hidden? Give a reduced fraction only.',
     dict(op='observe', items='KLMPQ', hidden=2, orders=['KPLQ', 'PLQK', 'LKQP'],
          seen='PL', query='K'), '4/5'),
    ('A seamstress cuts fifteen pieces of fabric of length 3/4 metre each. '
     'Another piece measures 5/8 metre. How many metres in total? '
     'Give just a single reduced fraction.',
     dict(op='calc', expr='15*(3/4)+5/8'), '95/8'),
]
