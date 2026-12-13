"""Exploratory tool-use choice on eight used exact-answer problems."""
import argparse
import json
from pathlib import Path
import re

from quality.decomp45.prepare import digest
from quality.plan46.collect import checked
from quality.public32.prepare import RULES
from .collect import assess
from .general import GENERAL, expected
from .prepare import OUT, stage

DECIDE = """For this step only, select a method to obtain the correct integer, without solving yet.
TEXT means reason directly and return the number.
CALC means write a standalone Python function to calculate the result. A separate restricted grader can evaluate it. Only basic builtins, no imports.
Consider whether calculation, enumeration, or simulation is useful, and whether it can be implemented reliably. Return only TEXT or CALC."""

PROGRAM = """For this step, defer the numeric reply. Write def answer(): with no arguments to calculate and return the requested integer. Use the given data and rules. Keep all iteration bounded. Return only that Python function."""


def jobs():
    return [dict(id=t['id'],requests=[['method',t['prompt']+'\n\n'+DECIDE,256],
              ['function',RULES+t['prompt']+'\n\n'+PROGRAM,1280]]) for t in GENERAL]


def score(root):
    from .prepare import problems
    from .strategies import generate
    health, generated = checked(root/'calculation',jobs())
    _, originals = checked(root/'solve',problems(),generate)
    decisions = json.loads((OUT/'choices.json').read_text())['rows']
    rows = []
    for task in GENERAL:
        key = task['id']
        option = generated[key,'method']
        raw = option['answer'].strip()
        valid = option['finish']=='stop' and raw in ('TEXT','CALC')
        pick = raw if valid else 'TEXT'
        function = generated[key,'function']
        python = assess_function(key,function)
        strict, relaxed = {}, {}
        for arm in ('DIRECT','PLAN','LONG','CUSTOM'):
            candidate = originals[key,arm]
            strict[arm] = assess(task,candidate)['status']
            match = re.fullmatch(r'\*\*(0|[1-9][0-9]*)\*\*',candidate['answer'].strip())
            relaxed[arm] = strict[arm]=='pass' or bool(candidate['finish']=='stop' and match
                                                     and match[1]==str(expected(key)))
        for label in ('pick','reverse'):
            relaxed[label] = relaxed[decisions[key][label]['pick']]
        rows.append(dict(id=key,method=pick,valid=valid,strict=strict,allow_bold=relaxed,
                         method_call=option['calls'][0],calc_call=function['calls'][0],calc=python,
                         text_sha256=digest(originals[key,'LONG']['answer'])))
    return dict(guard=health,rows=rows,summary=summary(rows))


def assess_function(key,item):
    from .collect import permitted, safe_assess
    if not permitted(item['answer']):
        return dict(status='restricted',checks={'withheld':1},grade_s=0)
    return safe_assess(dict(name='answer'),item['answer'],item['finish'],[[[],expected(key)]])


def summary(rows):
    if len(rows)!=8 or {r['id'] for r in rows}!={t['id'] for t in GENERAL}:
        raise ValueError('Incomplete reasoning comparison')
    def passed(row, method):
        return (row['calc']['status'] if method=='CALC' else row['strict']['LONG'])=='pass'
    return dict(always_text=sum(passed(r,'TEXT') for r in rows),
                always_calc=sum(passed(r,'CALC') for r in rows),
                routed=sum(passed(r,r['method']) for r in rows),
                invalid=sum(not r['valid'] for r in rows),
                chose_calc=[r['id'] for r in rows if r['method']=='CALC'],
                allow_bold={a:sum(r['allow_bold'][a] for r in rows) for a in rows[0]['allow_bold']})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    parser.add_argument('--reviewed', action='store_true')
    args = parser.parse_args()
    if args.reviewed:
        print(json.dumps(score(args.root),indent=2))
    else:
        stage(args.root/'calculation',jobs())
