"""Recheck the previously isolated four-row kernel with a fresh delivery screen."""
import json
from pathlib import Path
import sys

from jetson.speed84 import bundle, report

CANDIDATE = 'fea4d327f5bbaea30bf7cc315435a051dbb4017839eb08dd42076c100fd902cf'
FRESH = (
    ('wet_days', 'Given an iterable of rainfall amounts in millimetres, count values at least 1. Ignore None. Reject negative amounts. Read the iterable once.'),
    ('bin_totals', 'Given a list of (bin name, integer quantity) pairs, return a dictionary of total quantity by bin, excluding zero totals. Do not modify the input.'),
    ('label_path', 'Given a sequence of strings, trim each, discard blank strings and join the rest using a slash. An empty sequence gives an empty string.'),
)
CALLERS = (
    ('fare.py defines a fare in cents. rider.py must pay 250 for one ride and 750 for three. A returns 250 * rides. B returns 250 + rides.', 'A'),
    ('report.py calls tags.prefix(text) and needs "abc" for "abc:xyz" and "abc" for "abc". A returns text.split(":")[-1]. B returns text.partition(":")[0].', 'B'),
    ('store.py calls valid(n) for an integer quantity. 0 and 8 must pass, -1 and 9 must fail. A returns 0 <= n <= 8. B returns 0 < n < 9.', 'A'),
)
LIMIT = 128


def build(folder, gpu):
    bundle.build(folder, gpu, CANDIDATE, fresh=FRESH, callers=CALLERS, caller_limit=LIMIT)


def budget(rows):
    """Only the six long, four-proposal coding tasks use this accounting."""
    if sorted(r['case'] for r in rows) != sorted(sum(report.GROUPS, ())):
        raise ValueError('Expected exactly six long cases')
    passes = accepted = tokens = elapsed = 0
    for row in rows:
        t = row['timings']
        count, partial = divmod(t['draft_n'], 4)
        kept = t['draft_n_accepted']
        if (not count or partial or not 0 <= kept <= t['draft_n']
                or t['predicted_n'] != 1 + count + kept or t['predicted_ms'] <= 0
                or row['route'] != 'coding' or t['cache_n'] or row['finish'] != 'stop'):
            raise ValueError('Invalid four-proposal replay')
        passes += count
        accepted += kept
        tokens += t['predicted_n']
        elapsed += t['predicted_ms']
    cost = elapsed / passes
    target = 1000 * tokens / (60 * passes)
    # Include one initial token per request, as in the measured output total.
    needed = (60 * cost / 1000 - 1 - len(rows)/passes) / 4
    return dict(passes=passes, accepted=accepted, acceptance_pct=round(25 * accepted/passes, 3),
                tokens_per_pass=round(tokens/passes, 4), ms_per_pass=round(cost, 4),
                ms_per_token=round(elapsed/tokens, 4), target_ms_per_pass=round(target, 4),
                ms_to_save_at_same_yield=round(cost-target, 4),
                required_acceptance_pct_at_same_cost=round(100 * needed, 3))


def evaluate(folder):
    result = report.evaluate(folder, fresh=FRESH)
    for i in range(0, 6, 2):
        pair = [json.loads((folder/f'{j}.caller.json').read_text()) for j in (i, i+1)]
        a, b = [r['timings'] for r in pair]
        fields = ('prompt_n', 'predicted_n', 'draft_n', 'draft_n_accepted')
        if any(a.get(k) != b.get(k) for k in fields) or not 0 < a['predicted_n'] <= LIMIT:
            raise ValueError('Caller timing mismatch')
    for arm in ('A', 'B'):
        long = [r for i, tag in enumerate(report.ORDER) if tag == arm
                for r in map(json.loads, (folder/f'{i}.jsonl').read_text().splitlines())
                if r['case'] in sum(report.GROUPS, ())]
        result[arm]['physics'] = budget(long)
    return result


if __name__ == '__main__':
    folder = Path(sys.argv[1])
    if len(sys.argv) == 3:
        build(folder, sys.argv[2])
    else:
        print(json.dumps(evaluate(folder), indent=2, allow_nan=False))
