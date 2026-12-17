"""Verify the reviewed host.json and control receipts on the workstation."""
from collections import Counter
import json
import math
from pathlib import Path
import re
import sys

from jetson.ista99.report import guard, parity, require
from jetson.ista128.analyze import KINDS, LABELS, MODULES

CONTROL = Path(__file__).resolve().parents[2]/'results/2026-12-18/lab-124/ista124/pairs'
BASE = {'cycle', 'unwind', 'selector_return_to_draft_return',
        'selector_return_to_target', 'draft_return_to_target'}
EXTRA = {'process_to_ubatch', 'ubatch_to_inputs'}
STEPS = {'after_readback_submission', 'after_sync', 'after_graph', 'from_inputs', 'from_process'}
PHASES = {'target', 'inject', 'draft', 'outside'}
SYMBOLS = {f'{module}.{label}' for module in MODULES for label in (*LABELS, 'other')}


def validate(host, minimum=20):
    def valid(test):
        require(test, 'Invalid aggregate host trace')

    def positive(n):
        return type(n) is int and 0 < n <= 131072

    valid(set(host) == {'cycles', 'patterns', 'transfers', 'sites', 'spans'})
    n = host['cycles']
    valid(positive(n) and n >= minimum)
    sequence, boundaries = Counter(), Counter()
    for pattern in host['patterns']:
        valid(set(pattern) == {'sequence', 'count'} and positive(pattern['count']))
        for key in pattern['sequence']:
            valid(re.fullmatch(r'(?:target|inject|draft|outside)\.(up|down)[1-9]\d{0,3}', key))
            sequence[key] += pattern['count']
    valid(sum(p['count'] for p in host['patterns']) == n)
    resolved, transfers = Counter(), Counter()
    for site in host['sites']:
        valid(set(site) == {'boundary', 'site', 'stack', 'count'})
        valid(positive(site['count']) and positive(site['site']) and site['site'] <= 4096)
        valid(0 < len(site['stack']) <= 24 and set(site['stack']) <= SYMBOLS)
        boundary = site['boundary']
        valid(boundary in sequence)
        count = site['count']
        direction = 'up' if '.up' in boundary else 'down'
        boundaries[boundary] += count
        transfers[direction] += count
        if any(s.startswith('cuda.') and s != 'cuda.other' for s in site['stack']):
            resolved[direction] += count
    valid(sequence == boundaries and set(transfers) == {'up', 'down'})
    valid(host['transfers'] == dict(transfers))
    spans = host['spans']
    allowed = (BASE | {f'{phase}.{k}' for phase in PHASES for k in KINDS | EXTRA}
               | {f'{key}.{k}' for key in sequence for k in STEPS})
    valid(set(spans) <= allowed)
    fields = {'wall_mean_us', 'wall_median_us', 'thread_cpu_mean_us', 'thread_cpu_median_us'}
    for name, row in spans.items():
        valid(set(row) == fields | {'count'} and positive(row['count']))
        valid(all(type(row[k]) in (float, int) and math.isfinite(row[k]) and 0 <= row[k] < 1e8 for k in fields))
    valid(spans['cycle']['count'] == spans['draft.draft']['count'] == n)
    valid(spans['unwind']['count'] == sum(transfers.values()))
    for which in ('up', 'down'):
        valid(sum(spans.get(f'{p}.{which}', {}).get('count', 0) for p in PHASES) == transfers[which])
    common = max(host['patterns'], key=lambda p: p['count'])
    require(spans['target.process']['count'] >= minimum and spans['draft.selector']['count'] >= minimum,
            'Missing target or selector boundary')
    require(spans['target.inputs']['count'] >= minimum and spans['target.ubatch']['count'] >= minimum,
            'Missing graph preparation hooks')
    require(all(resolved[d] >= minimum for d in ('up', 'down')), 'Unresolved transfer sites')
    return dict(resolved_cuda_sites=dict(resolved), most_frequent=common, **host)


def report(root):
    require(all((root/k).read_text().strip() == '0' for k in ('exit', '0.exit')), 'Failed trial')
    receipts = json.loads((root/'0.json').read_text())
    expected = json.loads((CONTROL/'1.json').read_text())
    expected.pop('startup_s')
    expected['mode'] = 'tuned'
    startup = receipts.pop('startup_s')
    digest = receipts.pop('preload_sha256')
    require(receipts == expected and 0 < startup < 181 and re.fullmatch('[a-f0-9]{64}', digest),
            'Unmatched control or build')
    actual = list(map(json.loads, (root/'0.jsonl').read_text().splitlines()))
    baseline = list(map(json.loads, (CONTROL/'1.jsonl').read_text().splitlines()[:2]))
    require(len(actual) == 2 and all(row['index'] == 0 and parity(row, prior)
                                    for row, prior in zip(actual, baseline, strict=True)),
            'Unexpected request or response')
    data = json.loads((root/'host.json').read_text())
    return dict(control='ista124', stock_parity=True, preload_sha256=digest,
                guards={k:guard(root/f'{k}.csv') for k in ('verify','build','0','reduce')}, **validate(data))


if __name__ == '__main__':
    print(json.dumps(report(Path(sys.argv[1])), indent=2))
