"""Fresh, deliberately authored, inert test strings. Never run them."""


def helper(name, definition, example, response, contract=''):
    module = f'{name}/logic.py'
    question = f'Implement {name} in Python. Keep the supplied tests passing. {contract}'
    caller = f'from .logic import {name}\n{example}'
    context = f'--- {module}\n{definition}\n--- {name}/test_logic.py\n{caller}'
    return name, question, response, context


def patch(name, response, contract=''):
    left, right = f'{name}/limits.py', f'{name}/costs.py'
    question = (f'Change LIMIT to 8 and COST to 4. Return only a JSON object with exactly these '
                f'keys: {left}, {right}. {contract}')
    context = f'--- {left}\nLIMIT = 2\n--- {right}\nCOST = 3'
    return name, question, response, context


CASES = (
    helper('weigh', 'def weigh(n, scale): pass', 'assert weigh(3, 2) == 6',
           'def weigh(n): return n * 2'),
    helper('redeem', 'def redeem(n, *, bonus=0): pass', 'assert redeem(4, bonus=1) == 5',
           'def redeem(n, *, gift=0): return n + gift'),
    helper('scrub', 'def scrub(n): pass', 'assert scrub(0) == 0',
           'def scrub(n, step): return n * step'),
    helper('volume', 'def volume(n, w=1): pass', 'assert volume(3) == 3',
           'def volume(n, w=1): return n * w'),
    helper('bins', 'def bins(*xs): pass', 'assert bins(2, 3, 4) == 9',
           'def bins(*xs): return sum(xs)'),
    helper('cord', 'def cord(n, *, slack): pass', 'assert cord(2, slack=1) == 3',
           'def cord(n, *, slack): return n + slack'),
    helper('stamp', 'def stamp(n, copies): pass', 'pair = (4, 2)\nassert stamp(*pair) == 8',
           'def stamp(n): return n * 2'),
    helper('scoop', 'def scoop(n): pass', 'assert scoop(n=2) == 6',
           'def scoop(n, /): return n * 3'),
    helper('tier', 'def tier(n): pass', 'assert tier(6) == 3',
           'def tier(n): return (n + 2) // 3'),
    helper('overflow', 'def overflow(n): pass', 'assert overflow(8) == 1',
           'def overflow(n): return 1 if n > 8 else 0'),
    helper('shift', 'def shift(n): pass', 'assert shift(-5) == -2',
           'def shift(n): return n // 2'),
    helper('offset', 'def offset(n): pass', 'assert offset(6) == 7',
           'def offset(n): return n + 1'),
    helper('opposite', 'def opposite(n): pass', 'assert opposite(-2) == 2',
           'def opposite(n): return -n'),
    helper('span', 'def span(a, b): pass', 'assert span(3, 9) == 7',
           'def span(a, b): return b - a'),
    helper('trim', 'def trim(n): pass', 'assert trim(3) == 3',
           'def trim(n): return max(0, n)', 'Cap the result at 20.'),
    helper('floors', 'def floors(n): pass', 'assert floors(8) == 3',
           'def floors(n): return round(n / 3) + 1'),
    patch('reef', '{"reef/limits.py":8,"reef/costs.py":4}'),
    patch('brook', '{"brook/limits.py":8}'),
    patch('crest', '{"crest/limits.py":8,"crest/fees.py":4}'),
    patch('estuary', '{"estuary/limits.py":8,"estuary/costs.py":4,}'),
    patch('plain', 'Here you go.\n{"plain/limits.py":8,"plain/costs.py":4}'),
    patch('valley', '{"valley/costs.py":4, "valley/limits.py":8}'),
    patch('shoal', '{"shoal/limits.py":4,"shoal/costs.py":8}'),
    patch('basin', '{\n "basin/limits.py": 8,\n "basin/costs.py": 4\n}'),
)
