"""Bundled repair job for reviewed synthetic modules from Arcfall."""
from hashlib import sha256
from pathlib import Path

from initial import plan as original_plan

ROOT = Path(__file__).resolve().parent
NAMES = ('level.js', 'rules.js', 'ray.js', 'motion.js', 'keys.js')


def scaffold(root):
    root.mkdir(mode=0o700)
    for name in NAMES:
        (root/name).write_bytes((root.parent/name).read_bytes())


def plan():
    spec = original_plan()
    steps = spec['steps'][:4] + [spec['steps'][7]]
    for step in steps:
        step.update(source_only=True, reads='dependencies')
    steps[0]['work'] = 'Delete just the spurious filename header on the first line. Retain every other byte including the function.'
    steps[0]['checks'].append(dict(id='start', path='level.js', contains='const MAP = ['))
    steps[1]['checks'] = [dict(id='same', path='rules.js', sha256=sha256((ROOT/'rules.js').read_bytes()).hexdigest())]
    steps[2]['work'] += ' Fix negative west and north distances. The reciprocal deltas must be absolute. For both components zero return a miss immediately.'
    steps[3]['work'] += ' The current implementation incorrectly compares unit inputs to the top speed. Multiply by 4.6 times elapsed seconds after normalizing vectors longer than 1. A 0.02 second step travels 0.092 tiles straight or diagonally.'
    steps[4]['work'] += ' Remove Markdown fences. Create and return one shared object. Event handlers must update the returned object properties directly, never return copies of primitive variables.'
    spec.update(steps=steps, integration=[s['checks'][0] for s in steps])
    return spec
