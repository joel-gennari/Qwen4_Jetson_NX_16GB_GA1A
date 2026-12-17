"""Compare research guidance with a bounded ISTA prompt at fixed Short."""
from itertools import product,permutations,combinations
from quality.ista108 import tasks,keys

MORE = {
    'vans': ('logic', 'How many assignments of five distinct boxes to three named vans give each van at least one box, with no van receiving more than two boxes?'),
    'chips': ('logic', 'How many sequences of length 6 consist of zeros and ones, contain exactly three ones, and never contain three identical entries consecutively? Do not wrap around.'),
    'stage': ('logic', 'Find the minimum total cost to reach the top at step 8 from step 0. Each move goes up 1 or 2 steps. Exactly two moves must go up 2 steps. Pay only for landings. The costs at steps 1 through 8 are 7, 8, 1, 6, 5, 3, 4, 2 respectively.'),
    'dance': ('logic', 'How many orderings of five distinct dancers A B C D E in a row put A before B and D before E, with C next to neither A nor B?'),
}

HINT = {
    'logic': 'Use a small table of cases. Track one state at a time, exclude illegal cases and combine only disjoint counts or compare feasible costs. Check the total.',
    'math': 'Translate the quantities into an equation or a count. Check by substitution. Return the quantity asked for.',
    'patch': 'Trace a boundary case through each option. Reject any option that violates the caller contract.',
}


def schedule():
    jobs = []
    for i,(name,(kind,stem)) in enumerate((tasks.RESERVE | MORE).items()):
        ending = tasks.CHOICE if kind=='patch' else tasks.NUMBER
        question = stem+'\n'+ending
        base = tasks.guided(question)
        if base == question:
            raise ValueError('Missing specialist control')
        pair = [('guided',base),('compact',stem+'\n'+HINT[kind]+'\n'+ending)]
        for arm,prompt in pair[::(-1 if i%2 else 1)]:
            jobs.append(dict(name=name, kind=kind, arm=arm, limit=tasks.LIMIT, budget=512,
                             profile=arm, prompt=prompt))
    return jobs


def answers():
    vans = sum(sorted(s.count(v) for v in range(3))==[1,2,2] for s in product(range(3),repeat=5))
    chips = sum(s.count('1')==3 and '000' not in s and '111' not in s
                for s in map(''.join,product('01',repeat=6)))
    # Each double move skips one non-final step. Skipped steps cannot touch.
    prices = (7,8,1,6,5,3,4,2)
    stage = min(sum(prices)-prices[i]-prices[j] for i,j in combinations(range(7),2) if i+1<j)
    dance = sum(p.index('A')<p.index('B') and p.index('D')<p.index('E')
                and all(abs(p.index('C')-p.index(x))!=1 for x in 'AB') for p in permutations('ABCDE'))
    return dict(keys.reserved(),vans=str(vans),chips=str(chips),stage=str(stage),dance=str(dance))
