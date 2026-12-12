"""Reconstruct pooled generation rates from the paired pilot's rounded rates."""
from pathlib import Path
import json
from collections import defaultdict


def rates(path):
    groups = defaultdict(dict)
    for line in path.read_text().splitlines():
        r = json.loads(line)
        name, mode = r['task'], r['mode']
        if mode not in ('on','off') or mode in groups[name] or r['thinking_observed'] != (mode=='on'):
            raise ValueError('Unexpected mode, duplicate or signal mismatch')
        groups[name][mode] = r
    if not groups or any(set(pair)!= {'on','off'} or
            pair['on']['prompt_sha256']!=pair['off']['prompt_sha256'] for pair in groups.values()):
        raise ValueError('Unpaired prompts')
    for mode in ['off','on']:
        rows = [pair[mode] for pair in groups.values()]
        tokens = sum(r['generated'] for r in rows)
        seconds = sum(r['generated']/r['generation_tps'] for r in rows)
        wall = sum(r['wall_s'] for r in rows)
        yield mode, tokens, tokens/seconds, tokens/wall, wall/len(rows)


if __name__ == '__main__':
    results = Path(__file__).resolve().parents[1]/'results/2026-12-12/lab-07/quality'
    print('thinking\ttokens\tgeneration_tps\twall_tps\tmean_wall_s')
    for mode,n,speed,overall,wait in rates(results/'answers.jsonl'):
        print(f'{mode}\t{n}\t{speed:.2f}\t{overall:.2f}\t{wait:.1f}')
