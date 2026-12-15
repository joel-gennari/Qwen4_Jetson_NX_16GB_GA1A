"""Check the replay against the frozen workstation references and pool timings."""
import ast
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from quality.stock35.cases import VALUES
from jetson.stock73.bundle import blocks, requests


def digest(value):
    return sha256(value.encode()).hexdigest()


def edit_hash(source):
    # Match the Python 3.10 Jetson AST, including empty fields omitted in 3.13+.
    tree = ast.parse(source)
    kwargs = {'show_empty': True} if sys.version_info >= (3, 13) else {}
    return digest(ast.dump(tree, **kwargs).replace(', type_params=[]', ''))


def validate(row, task, engine, block):
    name, prompt, limit, kind = task
    expected = [] if engine == 'stock' else ['edits' if kind == 'edit' else 'coding']
    if ((row['name'], row['kind'], row['block'], row['engine']) != (name, kind, block, engine)
            or row['prompt_sha256'] != digest(prompt) or row['routes'] != expected
            or (engine == 'stock' and row['draft_n']) or row['cache_n']
            or row['thought'] is not (kind == 'short') or row['finish'] not in ('stop', 'length')
            or not 0 < row['predicted_n'] <= limit or not 0 < row['predicted_ms'] <= row['wall_s']*1000
            or not re.fullmatch('[0-9a-f]{64}', row['answer_sha256'])):
        raise ValueError(f'Invalid measurement for {engine} {name}')


def rates(rows):
    tokens = sum(r['predicted_n'] for r in rows)
    seconds = sum(r['predicted_ms'] for r in rows)/1000
    wall = sum(r['wall_s'] for r in rows)
    return dict(tokens=tokens, generation_s=round(seconds, 5), request_s=round(wall, 5),
                generation_tps=round(tokens/seconds, 4), request_tps=round(tokens/wall, 4))


def report(root):
    keys = {task[0]: edit_hash(ref) for task, ref in requests(1, False, True) if ref}
    keys.update({k: digest(json.dumps(v)) for k, v in VALUES.items()})
    results = {}
    rows = {engine: [] for engine in ('stock', 'boost')}
    for block, jobs in enumerate(blocks()):
        for engine, data in rows.items():
            batch = (root/f'{engine}{block}.jsonl').read_text().splitlines()
            if len(batch) != len(jobs):
                raise ValueError('Incomplete block')
            for line, task in zip(batch, jobs):
                row = json.loads(line)
                validate(row, task, engine, block)
                data.append(row)
    for kind in ('long', 'edit', 'short'):
        group = results[kind] = {}
        arms = {}
        for engine, data in rows.items():
            subset = arms[engine] = [r for r in data if r['kind'] == kind]
            stats = group[engine] = rates(subset)
            stats['cutoffs'] = [r['name'] for r in subset if r['finish'] == 'length']
            if kind == 'long':
                stats['unparsed'] = [r['name'] for r in subset if r['parsed_hash'] is None]
                stats['blocks_tps'] = [rates([r for r in subset if r['block'] == b])['generation_tps']
                                       for b in range(3)]
            else:
                stats['passed'] = [r['name'] for r in subset if r['finish'] == 'stop'
                                   and r['parsed_hash'] == keys[r['name']]]
        group['changed_answers'] = [a['name'] for a, b in zip(*arms.values())
                                    if a['answer_sha256'] != b['answer_sha256']]
        group['speed_ratio'] = round(group['boost']['generation_tps']/group['stock']['generation_tps'], 4)
    return results


if __name__ == '__main__':
    print(json.dumps(report(Path(sys.argv[1])), indent=2))
