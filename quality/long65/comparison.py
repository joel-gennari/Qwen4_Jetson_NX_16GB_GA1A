"""Include the second reviewer on the same questions, reporting gains and losses."""
from collections import Counter
import json

from .analysis import read
from . import evaluate, extended, recheck
from .trial import GROUPS, OUT


def tally(items):
    totals = {key: Counter() for key in (*evaluate.ARMS, 'source')}
    decisions = {key: Counter() for key in ('standard', 'source')}
    changes = {}
    for baseline in evaluate.ARMS:
        changes[baseline] = dict(won=[], lost=[])
    for before, after in items:
        scores = {key: extended.effective(before, key) for key in evaluate.ARMS}
        scores['source'] = after['score']
        for key, score in scores.items():
            totals[key][score] += 1
        for key in evaluate.ARMS:
            if (scores[key] == 'pass') != (scores['source'] == 'pass'):
                changes[key]['won' if scores['source'] == 'pass' else 'lost'].append(before['id'])
        decisions['standard'][before['calls'].get('evaluate', {}).get('decision', 'blocked')] += 1
        decisions['source'][after['calls']['source']['decision']] += 1
    return dict(n=len(items), scores=totals, verdicts=decisions, source_vs=changes)


def results():
    all_items = []
    splits = {}
    for group in recheck.GROUPS:
        items = list(zip(read(group), read('v'+group), strict=True))
        for a, b in items:
            if a['id'] != b['id']:
                raise ValueError('Unpaired answers')
            if 'category' not in a:
                a['category'] = 'code' if a['id'] == 'quota' else 'other'
        if group != 'known':
            all_items.extend(items)
        splits[group] = tally(items)
    if len(all_items) != 36:
        raise ValueError('Incomplete bank')
    return dict(all=tally(all_items), confirmation=tally(all_items[-12:]),
                code=tally([pair for pair in all_items if pair[0]['category'] == 'code']),
                other=tally([pair for pair in all_items if pair[0]['category'] == 'other']),
                splits=splits)


def health():
    groups = [*GROUPS, 'contrast', 'qualify', 'diagnostic', *evaluate.GROUPS,
              *extended.NATURAL, *extended.PROBES, *('v'+k for k in recheck.GROUPS)]
    trials = [json.loads((OUT/(name+'.json')).read_text()) for name in groups]
    calls = [c for d in trials for r in d['results'] for c in r['calls'].values()]
    return dict(jobs=len(groups), calls=len(calls), finishes=Counter(c['finish'] for c in calls),
                min_MiB=min(d['guard']['min_MiB'] for d in trials),
                max_C=max(d['guard']['max_C'] for d in trials))


if __name__ == '__main__':
    print(json.dumps(dict(comparison=results(), telemetry=health()), indent=2, sort_keys=True))
