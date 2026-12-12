"""Generate only synthetic public prompts and single digit targets for the native client."""
import argparse
import json
from pathlib import Path
from quality.repair18.replication import TASKS

TRAIN = [
    ('len(set("abca"))',3), ('sum(range(1, 5, 2))',4),
    ('17 % 6',5), ('len([x for x in range(8) if x % 3 == 0])',3),
    ('[2, 7, 4][-2]',7), ('int("101", 2)',5),
    ('len("ab,,c".split(","))',3), ('sum([True, True, False])',2),
]
TEST = [
    ('len(set([2, 5, 5, 0]) - {2})',2), ('len("abba".strip("a"))',2),
    ('sum(range(6, 0, -2)) % 10',2), ('len(dict.fromkeys("mississippi"))',4),
    ('sum(x % 3 for x in range(5))',4), ('"aaaaa".count("aa")',2),
    ('len(list(zip([1, 2], [9])))',1), ('[6, 8, 3, 9][::-2][-1]',8),
    ('len([0, 1, 2, 3, 4][1:-1:2])',2), ('(-7) % 5',3),
    ('sum(i < j for i in range(3) for j in range(3))',3), ('3 ^ 5',6),
    ('max(2, min(8, 4))',4), ('len("x  y  ".split(" "))',5),
    ('len(set("abc") ^ set("bcd"))',2), ('sum(map(int, "3021"))',6),
]
DEV = TASKS[:12]


def numeric(rows):
    return [(f'>>> print({expr})\n', value) for expr,value in rows]


def code(task):
    name, params, spec = task[:3]
    return f'# Python 3. Implement in a single return expression.\n# {spec}\ndef {name}({params}):\n    return'


def prompts(tests, tasks):
    return dict(train=numeric(TRAIN),test=numeric(tests),code=[code(t) for t in tasks])


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--trace',type=Path,help='Placement summary with selected gates')
    modes.add_argument('--limit',action='store_true')
    args = parser.parse_args()
    data = prompts(TEST,DEV)
    if args.limit:
        data = dict(prompts(TEST,DEV[4:5]),limit=128)
    if args.trace:
        data['selected'] = {k:v['selected'] for k,v in json.loads(args.trace.read_text()).items()}
    print(json.dumps(data))
