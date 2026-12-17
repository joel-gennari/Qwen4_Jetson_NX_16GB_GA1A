"""Integrate just the faster qualifying five-position IQ4_XS kernel."""
from pathlib import Path
import json
import sys

from jetson.ista116 import bundle as previous
from jetson.ista120 import variant

CONTROL = 'ista116'
GATES = previous.GATES


def build(out):
    base = Path(__file__).resolve().parents[2]
    root = base/'results/2026-12-17'
    candidates = {}
    for n in (118,119):
        summary = json.loads((root/f'lab-{n}/probe/summary.json').read_text())
        if summary['mode']:
            candidates[n] = summary
    winner = min(candidates,key=lambda n:candidates[n]['weighted_ns'][0][candidates[n]['mode']])
    selected = candidates[winner]
    if (variant.NAME != f'dense{winner}' or selected['mode'] != variant.MODE or
            tuple(selected['settings']) != variant.SPEC):
        raise ValueError('Recheck dense winner')
    previous.dense_bundle(out, variant, CONTROL, f'ista{winner}', variant.MARKERS)


if __name__ == '__main__':
    build(Path(sys.argv[1]))
