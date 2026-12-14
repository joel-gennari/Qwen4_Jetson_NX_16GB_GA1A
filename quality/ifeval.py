"""Prepare guarded direct Full requests and assemble Google IFEval response JSONL offline."""
import argparse
import hashlib
import json
from pathlib import Path

from quality.adaptive47.prepare import stage
from quality.design48.bench import checked

SHA256 = '67ffeee0fcb87c317c5b08a2de85557b4a7e96ada6178aa645b4954fe4b53d49'
BATCH = 16


def jobs(path):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise ValueError('Expected the pinned IFEval input file')
    rows = [json.loads(line) for line in data.splitlines()]
    if len(rows) != 541 or len({r['prompt'] for r in rows}) != len(rows):
        raise ValueError('Unexpected prompt count')
    return [dict(id=r['key'], requests=[['full', r['prompt'], 1536]]) for r in rows]


def batches(root, questions):
    for start in range(0, len(questions), BATCH):
        yield root/f'batch-{start//BATCH:02}', questions[start:start+BATCH]


def prepare(root, questions):
    root.mkdir(mode=0o700)
    for folder, items in batches(root, questions):
        stage(folder, items)


def export(root, questions):
    responses = []
    cutoffs = 0
    for folder, items in batches(root, questions):
        _, rows, answers = checked(folder, items)
        for item, row, answer in zip(items, rows, answers):
            if row['finish'] not in ('stop', 'length'):
                raise ValueError('Unexpected completion status')
            cutoffs += row['finish'] == 'length'
            responses.append(dict(prompt=item['requests'][0][1], response=answer))
    with (root/'responses.jsonl').open('x') as output:
        for pair in responses:
            print(json.dumps(pair), file=output)
    return dict(responses=len(responses), cutoffs=cutoffs)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('prepare', 'export'))
    parser.add_argument('data', type=Path)
    parser.add_argument('root', type=Path)
    args = parser.parse_args()
    root = args.root.resolve()
    checkout = Path(__file__).resolve().parents[1]
    if root == checkout or checkout in root.parents:
        parser.error('Use a private directory outside the checkout')
    requests = jobs(args.data)
    if args.action == 'prepare':
        prepare(root, requests)
    else:
        print(json.dumps(export(root, requests)))
