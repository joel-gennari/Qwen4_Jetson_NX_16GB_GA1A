"""Independent raw completions and Python output predictions for expert-only recurrence."""
import argparse
import json
from pathlib import Path
from quality.probe22.bank import prompts

DIGITS = [
    ('len(set("tea") & set("ate"))',3), ('len("  z    ".split())',1),
    ('sum([3, 5, 1][1:])',6), ('int("17", 8) % 10',5),
    ('len(range(9, 1, -3))',3), ('(8 | 3) & 7',3),
    ('len("abaa".split("a"))',4), ('sum([2, 1, 4][::2])',6),
    ('len("abc" * 3)',9), ('9 // 2 + 1',5),
    ('[0, 7, 4, 2][-3]',7), ('sum(i % 2 for i in range(9))',4),
    ('len({x // 2 for x in range(7)})',4), ('"abba".find("ba")',2),
    ('min([7, 9, 8][1:])',8), ('len(list(range(3, 3)))',0),
]

RULES = [
    ('last_debt','Zero-based index of the last negative integer, or -1 if absent.',
     lambda xs: max([i for i,x in enumerate(xs) if x<0],default=-1)),
    ('equal_neighbors','Count overlapping adjacent pairs of equal integers.',
     lambda xs: sum(a==b for a,b in zip(xs,xs[1:]))),
    ('inner_span','Return maximum minus minimum after discarding the first and last elements. Zero if nothing remains.',
     lambda xs: max(xs[1:-1],default=0)-min(xs[1:-1],default=0)),
    ('first_balance','First zero-based index where the sums strictly to its left and right agree. Return -1 if absent.',
     lambda xs: next((i for i in range(len(xs)) if sum(xs[:i])==sum(xs[i+1:])), -1)),
    ('odd_positions','Sum positive elements at odd zero-based indices.',
     lambda xs: sum(max(0,n) for n in xs[1::2])),
    ('pair_cost','Sum the smaller value in each consecutive nonoverlapping pair starting from index 0. Ignore a trailing singleton.',
     lambda xs: sum(map(min,xs[::2],xs[1::2]))),
    ('inverted','Count all pairs of indices i < j with xs[i] strictly greater than xs[j].',
     lambda xs: sum(a>b for i,a in enumerate(xs) for b in xs[i+1:])),
    ('runner_up','Second largest distinct integer, or zero if fewer than two distinct integers.',
     lambda xs: sorted(set(xs))[-2] if len(set(xs))>1 else 0),
    ('remove_outer','Drop the first and last occurrence of zero, preserving all remaining elements. One zero is removed once. Return a list.',
     lambda xs: [x for i,x in enumerate(xs) if x or (0 in xs[:i] and 0 in xs[i+1:])]),
    ('max_rise','Largest positive increase between consecutive integers, or zero if none.',
     lambda xs: max([0]+[b-a for a,b in zip(xs,xs[1:])])),
    ('singleton_sum','Sum values that occur exactly once, ignoring zeros.',
     lambda xs: sum(v for v in set(xs) if xs.count(v)==1)),
    ('replace_low','Return a list replacing each integer below the arithmetic mean with zero. Empty gives an empty list.',
     lambda xs: [v if v*len(xs)>=sum(xs) else 0 for v in xs]),
]
INPUTS = [[],[0],[1],[-2],[1,2],[2,-3],[-1,-1,-1],[0,0,0,0],[3,1,2,3],
          [4,0,4,0,1,0,7],[0,-2,2,0,0,-1],[-2,-4,-3,0,4],[2,2,1,1,-1],[8,5,8,3,3,3],
          [0,7,7,0],[5,0,2,0,7,0,6,0,5],[-5,-3,-2,-4],[-7,4,6,-3,1,0,0]]
TASKS = tuple((n,'xs','Given a list of integers xs. '+s,'',[],[([x],f(x)) for x in INPUTS])
              for n,s,f in RULES)


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--trace',type=Path)
    args = parser.parse_args()
    data = dict(prompts(DIGITS,TASKS),expert=True)
    if args.trace:
        data['learned'] = json.loads(args.trace.read_text())['arms'][2]
    print(json.dumps(data))
