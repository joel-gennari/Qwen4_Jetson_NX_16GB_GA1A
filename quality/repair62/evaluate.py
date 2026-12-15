"""Grade reviewed synthetic code only on the Mac using the restricted worker."""
from collections import Counter
from time import monotonic

from quality.grade import grade
from quality.response_format import function
from quality.repair62.report import metrics, require


def check(case, row, *, islower_check=False):
    if row['finish'] != 'stop':
        return dict(delivery='cutoff', solved=False)
    label, src = function(row['answer'], case.name, case.args)
    if not src:
        return dict(delivery=label, solved=False)
    started = monotonic()
    unit = grade(case.name, src, case.checks, islower_check=islower_check)
    integrated = grade('run', case.wrap(src), [case.example]+case.caller_checks,
                       islower_check=islower_check)
    # Avoid disclosing candidate names, exceptions or other free text.
    known = {'pass', 'wrong', 'mutated', 'parse', 'unsupported', 'timeout',
             'resource-limit', 'signature', 'NameError', 'IndexError', 'TypeError',
             'ValueError', 'KeyError', 'AttributeError', 'ZeroDivisionError'}

    def counts(grades):
        return dict(Counter(g if g in known else 'other_error' for g in grades))

    return dict(delivery=label, example=integrated[0] == 'pass',
                unit=counts(unit), caller=counts(integrated[1:]),
                solved=all(g == 'pass' for g in unit+integrated),
                grading_seconds=round(monotonic()-started, 4))


def evaluate(rows, *, islower_check=False):
    from quality.repair62.cases import CASES
    quants = ('IQ1_M', 'IQ2_XXS')
    require([(r['quant'], r['id']) for r in rows] == [(q, c.id) for q in quants for c in CASES],
            'Incomplete coding comparison')
    require([r['input'] for r in rows[:len(CASES)]] == [r['input'] for r in rows[len(CASES):]],
            'Unequal rendered input')
    results, winners = {}, {}
    for q in quants:
        group = [r for r in rows if r['quant'] == q]
        checks = {c.id: check(c, row, islower_check=islower_check)
                  for c, row in zip(CASES, group)}
        wins = winners[q] = {key for key, v in checks.items() if v['solved']}
        false_positives = [k for k, v in checks.items() if v.get('example') and not v['solved']]
        timing = metrics(group)
        grading = sum(v.get('grading_seconds', 0) for v in checks.values())
        results[q] = dict(solves=len(wins), delivery=dict(Counter(v['delivery'] for v in checks.values())),
                          example_only_passes=false_positives, timing=timing,
                          verified_per_hour=round(3600*len(wins)/(timing['seconds']+grading), 2),
                          cases=checks)
    a, b = (winners[q] for q in quants)
    return dict(islower_check=islower_check, models=results, gained=sorted(b-a), lost=sorted(a-b),
                shared=sorted(a & b), unit_checks=sum(len(c.checks) for c in CASES),
                caller_checks=sum(len(c.caller_checks) for c in CASES))
