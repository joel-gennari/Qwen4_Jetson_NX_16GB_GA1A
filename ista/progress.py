"""Rescore each retained ISTA step and compare it to the two IQ1_M references."""
from hashlib import sha256
import json

from ista.check import LAB, budget, controls
from jetson.ista99.report import report as down
from jetson.ista101.link import RECEIPT as down_manifest
from jetson.ista101.report import report as xs
from jetson.ista103.variant import RECEIPT as xs_manifest
from jetson.ista103.report import report as iq3

from jetson.ista107.variant import RECEIPT as iq3_manifest
from jetson.ista107.report import report as iq2

STEPS = ((99, down, down_manifest), (101, xs, xs_manifest), (103, iq3, iq3_manifest), (107, iq2, None))


def verify(root, score, pin):
    if pin and sha256((root/'qualification.txt').read_bytes()).hexdigest() != pin:
        raise ValueError('The next trial used a different control')
    summary = score(root)
    if summary != json.loads((root/'summary.json').read_text()) or not summary['retain_isolated']:
        raise ValueError(f'Check qualification of {root.parent.name}')
    return summary


def progress():
    baseline = controls()
    retained = []
    for number, score, pin in STEPS:
        root = LAB.parent/f'lab-{number}'/f'ista{number}'/'pairs'
        trial = verify(root, score, pin)
        arm = trial['new']['long']
        retained.append(dict(round=number, control_tps=trial['tuned']['long']['generation_tps'],
                             candidate_tps=arm['generation_tps'], request_tps=arm['wall_tps'],
                             gain_pct=trial['gain_percent']['generation_tps'],
                             wins=trial['wins'], ms_per_pass=arm['ms_per_pass']))
    current = arm['generation_tps']
    target = max(baseline['target_tps'], 0.90*baseline['matched_tps'])
    return dict(steps=retained, gain_from_96_pct=round(100*(current/baseline['ista_tps']-1),2),
                percent_of_matched_2k=round(100*current/baseline['matched_tps'],2),
                percent_of_production_32k=round(100*current/baseline['deployed_tps'],2),
                speed_target_reached=current >= target, **budget(arm,target))


if __name__ == '__main__':
    print(json.dumps(progress(), indent=2))
