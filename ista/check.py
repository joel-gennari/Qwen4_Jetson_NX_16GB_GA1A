"""Check both local controls and optionally regenerate the ISTA layer map."""
import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess

from jetson.ista96.bundle import RUNTIME
from jetson.ista96.report import report
from portability.inventory import TYPES, inspect_layout

ROOT = Path(__file__).resolve().parents[1]
REVISION = 'f5df44513bce6c091401337696d94e42a12b10ae'
LAB = ROOT / 'results/2026-12-17/lab-96'
PRODUCTION = 'results/2026-12-16/lab-86/summary.json'
INPUTS = (
    'snapshots/2026-12-12-boost/upstream', 'snapshots/2026-12-12-boost/weights.sha256',
    'portability/baseline.json', 'jetson/ista96', PRODUCTION, str(LAB.relative_to(ROOT)),
    *('jetson/' + name for name in RUNTIME),
)
FORMATS = {**TYPES, 12: 'Q4_K', 18: 'IQ3_XXS', 19: 'IQ1_S', 21: 'IQ3_S'}


def layout_for(target):
    header, layout = inspect_layout(target)
    if header != json.loads((LAB/'inventory.json').read_text())['target']:
        raise ValueError('Unexpected ISTA layout or metadata')
    return layout


def layers(layout):
    rows = ['layer,gate,up,down,role']
    for i in range(41):
        labels = []
        for op in ('gate', 'up', 'down'):
            dims, typ = layout[f'blk.{i}.ffn_{op}_exps.weight']
            if dims != ([512, 2048, 256] if op == 'down' else [2048, 512, 256]):
                raise ValueError(f'Unexpected dimensions at block {i}')
            labels.append(FORMATS[typ])
        rows.append(','.join([str(i), *labels, 'decoder' if i < 40 else 'excluded']))
    return '\n'.join(rows) + '\n'


def dense(layout):
    # Only 2D decoder tensors with the two types in the trace. These are
    # candidate shape matches. Metadata cannot identify the execution path.
    groups = Counter()
    for name, (dims, typ) in layout.items():
        if not name.startswith('blk.') or len(dims) != 2 or typ not in (8, 23):
            continue
        _, block, op = name.split('.', 2)
        if int(block) < 40:
            groups[op, dims[0], dims[1], 'Q8_0' if typ == 8 else 'IQ4_XS'] += 1
    rows = ['tensor,inputs,outputs,format,count']
    for key, count in sorted(groups.items()):
        rows.append(','.join(map(str, (*key, count))))
    return '\n'.join(rows) + '\n'


def budget(arm, target):
    for_pass = 1000 * arm['tokens'] / (arm['passes'] * target)
    return dict(target_tps=target, target_ms_per_pass=round(for_pass, 3),
                required_saving_ms=round(arm['ms_per_pass'] - for_pass, 3))


def controls():
    # Compare working files, including staged changes, against the intake revision.
    subprocess.run(['git', 'diff', '--exit-code', '--quiet', REVISION, '--', *INPUTS],
                   cwd=ROOT, check=True)
    pairs = report(LAB/'pairs')
    if pairs != json.loads((LAB/'pairs/summary.json').read_text()):
        raise ValueError('Round 96 rescore differs')
    deployed = json.loads((ROOT/PRODUCTION).read_text())['long']['boost']['generation_tps']
    return dict(deployed_tps=deployed, matched_tps=pairs['control']['long']['generation_tps'],
                ista_tps=pairs['tuned']['long']['generation_tps'],
                **budget(pairs['tuned']['long'], 47.37))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--target', type=Path, help='Optional ISTA first shard for layout check')
    args = parser.parse_args()
    stats = controls()
    saved = (ROOT/'ista/layers.csv').read_text()
    if args.target:
        layout = layout_for(args.target)
        if layers(layout) != saved or dense(layout) != (ROOT/'ista/dense.csv').read_text():
            parser.error('Layer map differs')
    rows = [line.split(',') for line in saved.splitlines()[1:] if line.endswith(',decoder')]
    stats['down'] = Counter(row[3] for row in rows)
    stats['gate_up'] = Counter(f'{row[1]}/{row[2]}' for row in rows)
    print(json.dumps(stats, indent=2))


if __name__ == '__main__':
    main()
