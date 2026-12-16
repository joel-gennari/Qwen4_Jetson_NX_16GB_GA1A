"""Time the installed Project Chat document operation on synthetic inputs only."""
import argparse
import json
from pathlib import Path
import sys
from time import monotonic
from unittest.mock import patch

# These boundaries are supplied by the fixture. No model predicts an edit region.
CASES = (
    ('txt', 'The ferry leaves at noon. Please arrive early.',
     'noon', 'midday', 'Replace noon with midday. Leave all other text as written.'),
    ('md', '- Meeting room: Cedar Hall\n- Bring a pencil and a notebook.',
     'Cedar Hall', 'Maple Hall', 'Change Cedar Hall to Maple Hall and keep all other words and formatting.'),
    ('txt', 'If the workshop fills up, contact Rowan before joining the waiting list.',
     'Rowan', 'Morgan', 'Replace Rowan with Morgan. Do not change anything else.'),
)
INTRO = ('Visitors can borrow a map from the front desk. The footpath follows the river to the old '
         'railway bridge. Allow an hour for the return walk. Bicycles can be left in the courtyard. '
         'Please bring a water bottle and check the forecast before you leave.')
END = ('The exhibition closes at five. A printed guide is available at reception in several languages. '
       'There is a cafe next to the garden with tables outside. The accessible entrance is on the '
       'east side of the building. Please return borrowed equipment on departure.')


def pairs():
    for index, (kind, passage, old, new, instruction) in enumerate(CASES):
        for section in ((True, False) if index == 1 else (False, True)):
            prefix, suffix = INTRO+'\n\n', '\n\n'+END
            whole = prefix+passage+suffix
            body = dict(op='document', format=kind, instruction=instruction,
                        text=passage if section else whole)
            yield index, body, prefix if section else '', suffix if section else '', whole.replace(old,new)


def measure(server):
    chat = server.Chat(None)
    generate, count, post, capacity = chat.generate, chat.count, server.post, server.capacity
    metrics = {}

    def timed(name, func):
        def wrapper(*args, **kwargs):
            start = monotonic()
            result = func(*args, **kwargs)
            metrics[name] = round(1000*(monotonic()-start), 3)
            return result
        return wrapper

    def cold(path, data):
        if path == 'v1/chat/completions':
            data = dict(data, cache_prompt=False)
        return post(path, data)

    def record(*args, **kwargs):
        row = generate(*args, **kwargs)
        t = row[2]
        if row[1] != 'stop' or t['cache_n'] or t['predicted_ms'] <= 0:
            raise ValueError('Expected complete cold generation')
        for key in ('prompt_n', 'prompt_ms', 'predicted_n', 'predicted_ms', 'cache_n'):
            metrics[key] = t[key]
        return row

    with patch.object(server, 'post', cold), patch.object(server, 'capacity', timed('capacity_ms', capacity)), \
            patch.object(chat, 'count', timed('count_ms', count)), patch.object(chat, 'generate', record):
        for index, body, first, last, expected in pairs():
            metrics.clear()
            rows = []
            start = monotonic()
            chat.action(body, rows.append)
            result, = rows
            exact = first+result['document']+last == expected
            if chat.history or chat.transcript:
                raise ValueError('Unexpected history')
            yield dict(case=index, passage=bool(first), exact=exact,
                       wall_ms=round(1000*(monotonic()-start), 3), **metrics)


def summary(rows):
    if [(r['case'],r['passage']) for r in rows] != [(i,bool(a)) for i,_,a,_,_ in pairs()]:
        raise ValueError('Incomplete or reordered comparison')
    result = {}
    for flag, name in ((False,'whole'),(True,'passage')):
        subset = [r for r in rows if r['passage'] == flag]
        if any(r['cache_n'] or min(r['wall_ms'], r['predicted_ms'], r['predicted_n']) <= 0 for r in subset):
            raise ValueError('Invalid cold timing')
        totals = {k: round(sum(r[k] for r in subset), 3) for k in
                  ('prompt_n','prompt_ms','count_ms','capacity_ms','predicted_n','predicted_ms','wall_ms')}
        totals['exact'] = sum(r['exact'] is True for r in subset)
        totals['generation_tps'] = round(1000*totals['predicted_n']/totals['predicted_ms'], 3)
        result[name] = totals
    return result


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument('--live', action='store_true')
    mode.add_argument('--report', type=Path)
    args = cli.parse_args()
    if args.live:
        sys.path.insert(0, str(Path.cwd()/'chat'))
        import server
        for entry in measure(server):
            print(json.dumps(entry, allow_nan=False), flush=True)
    else:
        print(json.dumps(summary(list(map(json.loads,args.report.read_text().splitlines()))),
                         indent=2, allow_nan=False))
