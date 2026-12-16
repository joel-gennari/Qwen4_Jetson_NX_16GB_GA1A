"""Align private tegrastats samples to long replies and pool request summaries."""
import json
from math import isfinite
from pathlib import Path
import re
import sys

from jetson.stock73.collect import ORDER, collect
from jetson.stock73.report import report

REFERENCE = Path('results/2026-12-16/lab-73')


def read_samples(path):
    samples = []
    for line in path.read_text().splitlines():
        stamp, hz, stats = line.split(maxsplit=2)
        t, mhz = float(stamp), int(hz)/1e6
        gpu = re.search(r'\bGR3D_FREQ\s+(\d+)%', stats)
        power = re.search(r'\bVDD_IN\s+(\d+)mW/', stats)
        if (not isfinite(t) or (samples and t <= samples[-1][0]) or mhz <= 0
                or not gpu or int(gpu[1]) > 100 or not power or int(power[1]) <= 0):
            raise ValueError('Invalid telemetry')
        samples.append((t, int(gpu[1]), mhz, int(power[1])))
    return samples


def summarize(samples, window, row):
    start, end = window
    wall = row['wall_s']
    if not (0 <= end-start-wall < 0.1 and 0 < row['first_s'] < wall):
        raise ValueError('Invalid request window')
    left, right = start+row['first_s'], start+wall
    inside = [s for s in samples if left <= s[0] <= right]
    # An activity value describes the period ending at that sample.
    if len(inside) < 21:
        raise ValueError('Insufficient generation samples')
    gaps = [b[0]-a[0] for a, b in zip(inside, inside[1:])]
    if max(*gaps, inside[0][0]-left, right-inside[-1][0]) > 0.5:
        raise ValueError('Sampling gap')
    _, loads, clocks, power = zip(*inside[1:])
    if not sum(loads):
        raise ValueError('No GPU activity')
    return dict(intervals=len(loads), span_s=round(sum(gaps), 5),
                max_gap_ms=round(max(gaps)*1000, 3), sum_pct=sum(loads),
                min_MHz=min(clocks), max_MHz=max(clocks), sum_mW=sum(power))


def lines(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def align(root):
    stats = {}
    for tag in ORDER:
        windows = lines(root/f'{tag}.windows')
        rows = lines(root/f'{tag}.jsonl')
        if len(rows) != len(windows) or any(a[1] > b[0] for a, b in zip(windows, windows[1:])):
            raise ValueError('Missing or overlapping windows')
        samples = read_samples(root/f'{tag}.samples')
        stats[tag] = {r['name']: summarize(samples, w, r) for w, r in zip(windows, rows)
                      if r['kind'] == 'long'}
    return stats


def pool(pairs):
    tokens = sum(row['predicted_n'] for row, _ in pairs)
    seconds = sum(row['predicted_ms']/1000 for row, _ in pairs)

    def weighted(field):
        return sum(row['predicted_ms']/1000 * s[field]/s['intervals'] for row, s in pairs)

    active = weighted('sum_pct')/100
    joules = weighted('sum_mW')/1000
    return dict(intervals=sum(s['intervals'] for _, s in pairs),
                generation_tps=round(tokens/seconds, 4),
                activity_pct=round(100*active/seconds, 3),
                estimated_active_s=round(active, 4),
                tokens_per_active_s=round(tokens/active, 4),
                min_MHz=min(s['min_MHz'] for _, s in pairs),
                max_MHz=max(s['max_MHz'] for _, s in pairs),
                input_W=round(joules/seconds, 3),
                estimated_J_per_token=round(joules/tokens, 5))


def analyze(root):
    report(root)  # Validate the Round 73 jobs, routes, cache and timing.
    stats = json.loads((root/'activity.json').read_text())
    groups = {'all': [], '0': [], '1': [], '2': []}
    changed = []
    for tag in ORDER:
        rows = lines(root/f'{tag}.jsonl')
        reference = lines(REFERENCE/f'{tag}.jsonl')
        for row, old in zip(rows, reference):
            if row['answer_sha256'] != old['answer_sha256']:
                changed.append([tag, row['name']])
            if row['kind'] == 'long':
                pair = row, stats[tag][row['name']]
                groups['all'].append(pair)
                groups[str(row['block'])].append(pair)
    result = {'changed_from_round73': changed}
    for group, pairs in groups.items():
        block = result[group] = {}
        for engine in ('stock', 'boost'):
            block[engine] = pool([(r, s) for r, s in pairs if r['engine'] == engine])
        block['active_rate_ratio'] = round(block['boost']['tokens_per_active_s']
                                           / block['stock']['tokens_per_active_s'], 4)
    return result


if __name__ == '__main__':
    if len(sys.argv) == 3:
        private, output = map(Path, sys.argv[1:])
        stats = align(private)
        collect(private, output)
        (output/'activity.json').write_text(json.dumps(stats, indent=2)+'\n')
        (output/'gpu.json').write_text(json.dumps(analyze(output), indent=2)+'\n')
    else:
        print(json.dumps(analyze(Path(sys.argv[1])), indent=2))
