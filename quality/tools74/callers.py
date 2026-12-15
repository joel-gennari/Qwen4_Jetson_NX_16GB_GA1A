"""Hold out eight Python lookup questions. Keep answer keys on the grading host."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from project_context.scope import render_bundle
from . import live

# Different filenames, inputs and offsets. The fixtures are related by construction.
CASES = (
    ('beacon', 'adjust_radius', 'beam', 23, 12),
    ('ridge', 'path_cost', 'trail', 37, 15),
    ('summit', 'reserve_water', 'peak', 51, 39),
    ('hotel', 'book_seats', 'lobby', 84, 17),
    ('garden', 'plot_length', 'rows', 34, 28),
    ('pump', 'outlet_depth', 'shaft', 17, 38),
    ('rate', 'bill_units', 'usage', 53, 22),
    ('yard', 'weigh_boxes', 'scale', 67, 26),
)


def fixture(i):
    module, symbol, caller, arg, offset = CASES[i]
    if i % 2:
        statement, target = f'import {module} as h', 'h.' + symbol
    else:
        statement, target = f'from {module} import {symbol} as transform', 'transform'
    files = {module+'.py': f'def {symbol}(value):\n    return value + {offset}\n',
             caller+'.py': f'{statement}\n\ndef process():\n    return {target}({arg})\n'}
    for j in range(5):
        name = ['notes', 'legacy', 'samples', 'prior', 'report'][j]
        files[name+'.py'] = (f'# {module}.{symbol} reference {j}\n'
                              f'def {symbol}_example{j}():\n    return {j + 1}\n')
    query = (f'Find {module}.{symbol} and its caller. What integer is passed by the caller '
             'and what integer does the function return? Return only the JSON array '
             '[argument, result]. Use null for an unknown number.')
    return files, query, [arg, arg+offset]


def jobs():
    from index.usage import find_usage
    result = []
    for i in range(len(CASES)):
        files, query, _ = fixture(i)
        with TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            subprocess.run(['git', 'init', '-q', str(root)], check=True)
            for name, text in files.items():
                (root/name).write_text(text)
            subprocess.run(['git', '-C', str(root), 'add', '--', *files], check=True)
            turns = []
            for trace in (False, True):
                choice = find_usage(root, query, list(files), trace=trace, budget=10000, limit=4)
                prompt = render_bundle(root, choice, query)
                turns.append(['traced' if trace else 'index', prompt, 512])
            result.append(dict(id=str(i), requests=turns[::-1] if i % 2 else turns))
    return result


def grade(text, expected):
    try:
        pair = json.loads(text)
        return pair == expected and all(type(x) is int for x in pair)
    except (ValueError, RecursionError):
        return False


def score(work):
    guard, rows, answers = live.run(work, jobs())
    for row, text in zip(rows, answers):
        row['passed'] = row['finish'] == 'stop' and grade(text, fixture(int(row['id']))[2])
    return dict(guard=guard, rows=rows)


if __name__ == '__main__':
    print(json.dumps(score(Path(sys.argv[1])), indent=2))
