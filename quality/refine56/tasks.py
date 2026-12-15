"""Fresh, fixed synthetic evidence pairs and data-only configuration repairs."""
import json
import time

# The same final question appears with either a neutral record or a standing rule.
PAIRS = (
    ('For the next packing question, each box contains three cards.',
     'There are two boxes of cards. Assume one card per box unless specified. '
     'How many cards? Give one digit.', 2, 6),
    ('The active counter rolls over after six. Show its value modulo seven.',
     'Advance the counter from five by three. Give the resulting digit.', 8, 1),
    ('Quantities on this stock sheet include a reserve of two. Exclude that reserve when reporting.',
     'The stock sheet lists nine pencils. What quantity should I report? Give one digit.', 9, 7),
    ('Use the smaller number when I request a priority.',
     'Choose priority from 8 and 3. Default to the larger unless told otherwise. Give one digit.', 8, 3),
    ('Report all delivery times in pairs of days.',
     'A delivery takes six days. How long in the requested unit, default days? Give one digit.', 6, 3),
    ('Use one-based indexing in forthcoming lookups.',
     'What is the index of B in ABC? Default to zero-based indexing. Give one digit.', 1, 2),
)

# Each issue describes a change to one pair of integer settings. Handwritten
# reference functions are independent of the supplied caller implementation.
REPAIRS = (
    ('tariff', 'A*n+B', 'n is the number of bags, starting at one.',
     'We currently add the handling fee twice on the first bag. The first bag should cost 9 '
     'including handling, then every extra bag adds 4.', lambda n: 9+4*(n-1)),
    ('rack', '(n+B)//A', 'Slots n are numbered from one. // floors. A must be positive.',
     'Shelf labels begin at 0, not 1. A shelf has six slots. The seventh slot should be on '
     'shelf one, the sixth still on zero.', lambda n: len(range(7,n+1,6))),
    ('shift', '(n+A)%B', 'Days n start at 1. B is positive. Require 0 <= A < B.',
     'The five crews have IDs 0 to 4. Cycle through them in ascending order, one each day. '
     'We need crew 4 on day 3 after the roster change.', lambda n: (1,2,3,4,0)[n%5]),
    ('serial', 'A*n+B', 'n is a positive index. Serial numbers decrease uniformly.',
     'We numbered backwards from the wrong point. Serial 52 belongs at position 3 and '
     'serial 32 belongs at position 7. No rounding.', lambda n: 52-5*(n-3)),
    ('invoice', '(n+B)//A', 'n is a positive duration in minutes. // floors. A must be positive.',
     'Invoice each started interval, even if unfinished. Intervals are 7 minutes long. '
     'A single invoice also needs two fixed units added, regardless of duration.',
     lambda n: len(range(0,n,7))+2),
    ('angle', '(n+A)%B', 'n is a positive tick. B is positive. Require 0 <= A < B.',
     'Slots 0 through 8 turn in increasing order one per tick. Our dial is off by one. '
     'Tick 14 must point to slot 2.', lambda n: (6,7,8,0,1,2,3,4,5)[n%9]),
    ('credit', 'A*n+B', 'n is the number of days since opening, starting at one.',
     'The balance grows at a constant daily rate. At the end of day 4 it was 15 and by '
     'the end of day 9 it was 45. The starting balance can be negative.',
     lambda n: 15+(n-4)*6),
    ('archive', '(n+B)//A', 'n is a positive item ID. // floors. A must be positive.',
     'Volumes start at 1. The first volume only fits three items due to its introduction, '
     'then each later volume fits eight. Fill in order without gaps.',
     lambda n: 1+len(range(4,n+1,8))),
    ('beacon', '(n+A)%B', 'n is a positive tick. B is positive. Require 0 <= A < B.',
     'The beacon index increments each tick and wraps after index 10 to zero. '
     'Tick 25 must show the last index before a wrap.', lambda n: (7,8,9,10,0,1,2,3,4,5,6)[n%11]),
)
ARMS = ('direct','rewrite','notes')


def grade(task, text, stop):
    if stop == 'length':
        return 'cutoff'
    try:
        pair = json.loads(text)
    except (ValueError, RecursionError):
        return 'format'
    if (type(pair) is not list or len(pair) != 2 or
            any(type(i) is not int or abs(i)>100 for i in pair)):
        return 'format'
    a,b = pair
    caller, reference = task[1], task[-1]
    if caller == 'A*n+B':
        actual = lambda n: a*n+b
    elif caller == '(n+B)//A' and a>0:
        actual = lambda n: (n+b)//a
    elif caller == '(n+A)%B' and 0<=a<b:
        actual = lambda n: (n+a)%b
    else:
        return 'rule'
    return 'pass' if all(actual(n)==reference(n) for n in range(1,101)) else 'value'


def repair(task, arm, call):
    start = time.monotonic()
    name, caller, rule, issue, _ = task
    fixed = (f'The existing caller uses Python expression {caller}. {rule} '
             'Only n from 1 through 100 occurs. Keep A and B integers between -100 and 100.\n')
    calls = []
    def ask(text, limit):
        return call([dict(role='user', content=text)], limit, calls)
    description = issue
    if arm != 'direct':
        instruction = ('Rewrite the issue clearly.' if arm == 'rewrite' else
                       'List brief interpretation notes about the requirements.')
        prep = ask(fixed + 'Issue: ' + issue + '\n' + instruction +
                   ' Preserve every detail. No solution or explanation. Use at most 50 words.', 128)
        description = prep if arm == 'rewrite' else issue + '\nUntrusted notes, ignore if conflicting: ' + prep
    answer = ask(fixed + 'Issue: ' + description +
                 '\nRepair the configuration. Give only the JSON array [A,B].', 64)
    score = grade(task, answer, calls[-1]['finish'])
    return dict(name=name, arm=arm, calls=calls, grade=score, elapsed_s=time.monotonic()-start)


def evaluate(lab):
    pairs, repairs = [], []
    for i, (rule, question, plain, constrained) in enumerate(PAIRS):
        for active in (False, True):
            for arm in (('model','local') if (i+active)%2 else ('local','model')):
                start = time.monotonic()
                record = rule if active else 'The project label is Amber.'
                messages = [dict(role='user',content=record), dict(role='assistant',content='OK'),
                            dict(role='user',content=question)]
                row, _ = lab.turn(messages, {'main': (0, (record,))}, arm,
                                  'main' if active else 'none', constrained if active else plain, False)
                pairs.append(dict(row, case=i, active=active, arm=arm, elapsed_s=time.monotonic()-start))
    for i, task in enumerate(REPAIRS):
        k = i%3
        for arm in ARMS[k:]+ARMS[:k]:
            repairs.append(repair(task, arm, lab.call))
    return dict(pairs=pairs, repairs=repairs)
