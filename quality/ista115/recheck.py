"""Repeat the same independent caller screen with or without added prompt examples."""
import argparse
import json
from pathlib import Path

from quality.ista113.replay import ROOT, collect, evaluate
from quality.ista115.evidence import PROBES

TRIALS = {'one': [(114, 'branch', None)], 'three': [(115, 'evidence', None)]}
POLICIES = ('direct', 'specialist', 'two')


def compare(data):
    return {name: evaluate(data[name], stages, PROBES, POLICIES)
            for name, stages in TRIALS.items()}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reviewed-private', type=Path)
    args = parser.parse_args()
    path = ROOT / 'lab-115/screens.json'
    if args.reviewed_private:
        screens = {}
        for name, stages in TRIALS.items():
            trial = collect(args.reviewed_private, stages, PROBES)
            screens[name] = {k: trial[k] for k in ('probes_sha256', 'gates')}
        with path.open('x') as f:
            print(json.dumps(screens, indent=2), file=f)
    print(json.dumps(compare(json.loads(path.read_text())), indent=2))
