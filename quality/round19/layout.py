"""Secondary project scoring with separate file fences accepted in both strategies."""
import argparse
import json
from pathlib import Path
import re

from quality.round19 import evaluate as e, prepare as p, report
from quality.round19.files import reread


def normalize(text):
    fence = p.FENCE
    block = fence + r'(?:python|py)?\s*\n(.*?)' + fence
    match = re.fullmatch(r'\s*' + block + r'\s*' + block + r'\s*', text, re.S)
    return '\n'.join(match.groups()) if match else text


def check(label, first, retry):
    folder = p.ROOT/label
    baseline = reread(folder,'first',first)
    retries = reread(folder,'next',retry)
    records = []
    for task, (row, answer) in zip(p.bank(label), baseline):
        name = task[0]
        def score(r, text):
            normalized = normalize(text)
            raw = {k:v for k,v in r.items() if k not in ('results','grade_s')}
            return e.assess(label, task, dict(raw, answer_sha256=e.digest(normalized)), normalized)
        original, sources = score(row, answer)
        repeated = focused = original
        if not report.accepted(original):
            changes = []
            failed = [i for i in (0,1) if not p.public(original['results'][i])] or [0,1]
            for r, text in retries:
                if r['name'] != name:
                    continue
                if r['arm']=='repeat':
                    repeated, _ = score(r, text)
                elif r['part'] in failed:
                    changes.append(score(r, text))
            if sorted(r['part'] for r, _ in changes) != failed:
                raise ValueError('Missing targeted attempts')
            focused = e.combine(task, original, sources, changes)
        records.append(dict(name=name, split_blocks=normalize(answer)!=answer,
                            first=report.solved(original), repeat=report.solved(repeated),
                            targeted=report.solved(focused), first_status=[v['status'] for v in original['results']]))
    return dict(solves={k:sum(x[k] for x in records) for k in ['first','repeat','targeted']},
                gained=[r['name'] for r in records if r['targeted'] and not r['first']], details=records)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('label', choices=['projects','projects_check'])
    parser.add_argument('--first', type=Path, required=True)
    parser.add_argument('--retry', type=Path, required=True)
    print(json.dumps(check(**vars(parser.parse_args())),indent=2))
