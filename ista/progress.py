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

from jetson.ista116 import report as dense_q8, variant as step116
from jetson.ista120 import report as dense_iq4, variant as step120
from jetson.ista123 import report as down_xxs, variant as step123
from jetson.ista124 import report as gate_iq1, variant as step124
from jetson.ista125.pin import RECEIPT
from jetson.ista129.report import report as four_rows
from jetson.ista130.bundle import PINS
from jetson.ista130.report import report as scheduler
from jetson.ista130.pin import ENGINE

STEPS = ((99, down, down_manifest), (101, xs, xs_manifest), (103, iq3, iq3_manifest),
         (107, iq2, step116.RECEIPT), (116, dense_q8.report, step120.RECEIPT),
         (120, dense_iq4.report, step123.RECEIPT), (123, down_xxs.report, step124.RECEIPT),
         (124, gate_iq1.report, RECEIPT), (129, four_rows, PINS['ista129']),
         (130, scheduler, ENGINE))


def draft_goal(arm, target=50):
    """Six cold requests. Hold outputs and cost per four-proposal pass fixed."""
    passes, remainder = divmod(arm['proposed'],4)
    tokens = arm['tokens']
    if remainder or not passes or tokens != 6 + passes + arm['accepted']:
        raise ValueError('Unexpected proposal accounting')
    max_passes = int(tokens*passes/(target*arm['generation_s']))
    if max_passes < 1:
        raise ValueError('No full pass fits')
    return dict(generation_tps=arm['generation_tps'], passes=passes, max_passes=max_passes,
                acceptance_pct=round(100*arm['accepted']/arm['proposed'],2),
                required_acceptance_pct=round(100*(tokens-6-max_passes)/(4*max_passes),2),
                **budget(dict(arm, passes=passes),target))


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
        day = LAB.parent if number < 123 else LAB.parent.parent/'2026-12-18'
        root = day/f'lab-{number}'/f'ista{number}'/'pairs'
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
                owner_goal=budget(arm,50),
                draft_goals={name:draft_goal(trial['new'][name]) for name in ('long','thinking')},
                speed_target_reached=current >= target, **budget(arm,target))


if __name__ == '__main__':
    print(json.dumps(progress(), indent=2))
