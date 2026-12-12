"""Replay supervised choices based on two public checks, without calling a model."""
import json
from pathlib import Path

from quality.direct25.cases import BANK, SHORT
from quality.review27.replicate import FRESH

ROOT = Path(__file__).resolve().parents[2] / 'results/2026-12-13'


def read(path):
    return json.loads((ROOT / path).read_text())['rows']


def needs_retry(status, displayed):
    if status in ('format', 'cutoff'):
        return True
    if len(displayed) != 2:
        raise ValueError('Missing public observations')
    return any(value != 'pass' for value in displayed)


def keyed(rows, names):
    data = {r['name']: r for r in rows}
    if set(data) != set(names) or len(data) != len(rows):
        raise ValueError('Incomplete or duplicate outcomes')
    for r in rows:
        if (r['status'] not in ('pass','wrong','cutoff','format') or
                len(r['checks']) != (0 if r['status'] in ('cutoff','format') else 82) or
                (r['status'] == 'pass') != (set(r['checks']) == {'pass'}) or
                min(r['wall_s'],r['grade_s']) <= 0):
            raise ValueError('Invalid grade or request cost')
    return data


def replay(names, first, alternative=None, *, conditional=False, review=False):
    base = keyed(first, names)
    other = keyed(alternative, names) if alternative is not None else {}
    if conditional and not other:
        raise ValueError('No fallback')
    if other:
        for name, r in other.items():
            a = base[name]
            if review:
                if r['first_budget'] != a['budget'] or r['budget'] != 512:
                    raise ValueError('Different review budget')
            elif (not r['direct'] or a['direct'] or r['budget'] != a['budget'] or
                  r['prompt_sha256'] != a['prompt_sha256']):
                raise ValueError('Unmatched direct replay')
    # No hidden check or final pass/fail flag participates in this decision.
    chosen = [n for n,r in base.items() if other and (not conditional or
              needs_retry(r['status'] if not r['checks'] else 'graded',r['checks'][:2]))]
    calls = list(first) if not other or conditional or review else []
    calls.extend(other[n] for n in chosen)
    final = {n:other[n] if n in chosen else base[n] for n in names}
    def wins(rows):
        return {n for n,r in rows.items() if r['status']=='pass'}
    solved = wins(final)
    cost = sum(r['wall_s']+r['grade_s'] for r in calls)
    return dict(solved=len(solved), gained=sorted(solved-wins(base)), lost=sorted(wins(base)-solved),
                missed_available_fixes=sorted(wins(other)-solved), calls=len(calls),
                selected=sorted(chosen), request_grade_s=round(cost,2),
                solves_hour=round(len(solved)*3600/cost,2))


def summary():
    pairs = read('lab-25/fresh.json')
    out = {}
    for group,names,budget in [('off30',BANK,0),('short6',SHORT,512),('off12',FRESH,0)]:
        if group=='off12':
            first = read('lab-27/first.json')
        else:
            first = [r for r in pairs if not r['direct'] and r['budget']==budget]
        group_rows = out[group] = dict(ordinary=replay(names, first))
        if group!='off12':
            direct = [r for r in pairs if r['direct'] and r['budget']==budget]
            for gated,key in [(False,'direct_first'),(True,'direct_retry')]:
                group_rows[key] = replay(names, first, direct, conditional=gated)
        if not budget:
            reviews = (read('lab-27/repeat_short.json') if group=='off12' else
                       read('lab-27/short.json')+read('lab-27/extend.json'))
            for gated,key in [(False,'all_short_reviews'),(True,'selective_short_reviews')]:
                group_rows[key] = replay(names, first, reviews, conditional=gated, review=True)
    return out


if __name__=='__main__':
    print(json.dumps(summary(), indent=2))
