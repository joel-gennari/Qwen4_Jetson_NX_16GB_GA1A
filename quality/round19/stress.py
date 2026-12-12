"""Secondary cases for credited logic answers only. Use only reviewed replies."""
import argparse
import json
from pathlib import Path
from quality.round19 import prepare as p, evaluate as e, report
from quality.round19.extra import EXTRA
from quality.round19.files import reread


def check(label, first, retry):
    folder = p.ROOT/label
    report.report(label)
    records = reread(folder,'first',first) + reread(folder,'next',retry)
    rows = []
    for name, params, *_ in p.bank(label):
        for arm in ('plain','examples','rewrite'):
            choice = [(r,a) for r,a in records if r['name']==name and r['arm']==arm]
            if not choice:
                break
            r, answer = choice[0]
            if report.solved(r):
                if arm == 'rewrite':
                    src, = e.definitions(answer, [(name,params)])
                else:
                    src = e.source(name,params,answer)
                rows.append(dict(name=name, arm=arm, checks=e.grade(name,src,EXTRA[name])))
            if report.accepted(r):
                break
    return rows


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('label', choices=['logic','logic_check'])
    parser.add_argument('--first', type=Path, required=True)
    parser.add_argument('--retry', type=Path, required=True)
    print(json.dumps(check(**vars(parser.parse_args())),indent=2))
