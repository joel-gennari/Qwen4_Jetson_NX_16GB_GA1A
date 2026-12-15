"""Paired descriptive scores. Each independent question counts once per workflow."""
from collections import Counter
import json
from . import evaluate, extended
from .trial import OUT


def read(name):
    return json.loads((OUT/(name + '.json')).read_text())['results']


def paired(items):
    totals = {arm: Counter() for arm in evaluate.ARMS}
    verdicts = Counter()
    changed_inputs, gains, losses, direct_gains, direct_losses = [], [], [], [], []
    for item in items:
        key = item['id']
        calls = item['calls']
        verdict = calls.get('evaluate', {}).get('decision', 'blocked')
        verdicts[verdict] += 1
        if verdict == 'keep' and 'shared' not in item:
            if calls['distilled']['prompt_sha256'] != calls['checked']['prompt_sha256']:
                raise ValueError('Kept draft did not reproduce prompt')
            if calls['distilled']['answer_sha256'] != calls['checked']['answer_sha256']:
                changed_inputs.append(key)
        scores = {arm: extended.effective(item, arm) for arm in totals}
        for arm, score in scores.items():
            totals[arm][score] += 1
        for arm, won, lost in [('distilled', gains, losses), ('direct', direct_gains, direct_losses)]:
            if scores[arm] != 'pass' and scores['checked'] == 'pass':
                won.append(key)
            if scores[arm] == 'pass' and scores['checked'] != 'pass':
                lost.append(key)
    return dict(n=len(items), scores=totals, decisions=verdicts, gained_vs_distilled=gains,
                lost_vs_distilled=losses, gained_vs_direct=direct_gains, lost_vs_direct=direct_losses,
                changed_replies_on_identical_requests=changed_inputs)


def natural():
    pilot = read('fresh')
    for r in pilot:
        r['category'] = 'code' if r['id'] == 'quota' else 'other'
    mixed = [r for k in extended.NATURAL[:3] for r in read(k)]
    confirmation = [r for k in extended.NATURAL[3:] for r in read(k)]
    items = pilot + mixed + confirmation
    if len(set(i['id'] for i in items)) != 36:
        raise ValueError('Unpaired bank')
    return dict(pilot=paired(pilot), mixed=paired(mixed), confirmation=paired(confirmation),
                all=paired(items), code=paired([i for i in items if i['category'] == 'code']),
                other=paired([i for i in items if i['category'] == 'other']))


def probes():
    data = [r for name in extended.PROBES for r in read(name)]
    if len({(r['id'], r['changed']) for r in data}) != 24:
        raise ValueError('Unpaired probes')
    result = {}
    for mode in ('standard', 'source'):
        def counts(changed):
            return Counter(r['calls'][mode]['decision'] for r in data if r['changed'] == changed)

        result[mode] = dict(faithful=counts(False), changed=counts(True),
                            missed=[r['id'] for r in data if r['changed']
                                    and r['calls'][mode]['decision'] != 'replace'],
                            flagged_faithful=[r['id'] for r in data if not r['changed']
                                              and r['calls'][mode]['decision'] != 'keep'])
    return result


if __name__ == '__main__':
    print(json.dumps(dict(natural=natural(), controlled=probes()), indent=2, sort_keys=True))
