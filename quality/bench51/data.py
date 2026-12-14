"""Deterministic prompt-only subsets. Keep downloaded source files on the grading host."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path

from quality.public32.prepare import NAMES

# Suite, filename, pinned archive digest, total count and development count.
SUITES = {
    'humaneval': ('HumanEvalPlus.jsonl.gz',
                  '272720b90ac375502c8ed23cd791c2a93dfb22a911641a494da74a426c09f101', 164, 30),
    'mbpp': ('MbppPlus.jsonl.gz',
             'af43697e8791c4c149bdfd6b489d8b5412507551ac20e28a439f650b8225db63', 378, 30),
    'gsm8k': ('gsm8k.jsonl',
              '3730d312f6e3440559ace48831e51066acaca737f6eabec99bccb9e4b3c39d14', 1319, 50),
    'ifeval': ('ifeval.jsonl',
               '67ffeee0fcb87c317c5b08a2de85557b4a7e96ada6178aa645b4954fe4b53d49', 541, 40),
}
SEED = 'GA1A-51-20261214'
SPLITS = ('dev', 'confirm', 'transfer')
CONFIRM = 10

CODE = ('Implement the following Python task. Return only a complete Python solution, '
        'including the function definition and any necessary imports. '
        'Do not include prose, Markdown fences or test calls.\n\n')
MATH = ('\n\nWrite the final numeric answer on its own last line in the form '
        '#### number, without units or currency symbols.')


def _identity(suite, index, row):
    if suite == 'gsm8k':
        return f'gsm8k/{index}'
    if suite == 'ifeval':
        return f"ifeval/{row['key']}"
    return row['task_id']


def _prompt(suite, row):
    if suite == 'ifeval':
        return row['prompt']
    if suite == 'gsm8k':
        return row['question'] + MATH
    return CODE + row['prompt']


def _select(data_dir, suite, split):
    """Return grading data locally. Never transmit these rows to inference."""
    if suite not in SUITES or split not in SPLITS:
        raise ValueError('Unknown suite or split')
    name, checksum, total, n = SUITES[suite]
    raw = (Path(data_dir)/name).read_bytes()
    if hashlib.sha256(raw).hexdigest() != checksum:
        raise ValueError(f'Unexpected {name} checksum')
    if name.endswith('.gz'):
        raw = gzip.decompress(raw)
    records = [json.loads(line) for line in raw.splitlines()]
    rows = {_identity(suite, i, row): row for i, row in enumerate(records)}
    if len(records) != total or len(rows) != total:
        raise ValueError('Wrong record count or duplicate ID')
    if suite == 'humaneval':
        for index, entry in NAMES.items():
            if rows.pop(f'HumanEval/{index}')['entry_point'] != entry:
                raise ValueError('Round 32 identity mismatch')

    def rank(task_id):
        return hashlib.sha256(f'{SEED}/{suite}/{task_id}'.encode()).digest()

    ordered = sorted(rows, key=rank)
    start = n if split == 'confirm' else n + CONFIRM
    chosen = ordered[:n] if split == 'dev' else ordered[start:start+CONFIRM]
    if len(chosen) != (n if split == 'dev' else CONFIRM):
        raise ValueError('Incomplete subset')
    return {key: rows[key] for key in chosen}


def load(data_dir, suite, split='dev'):
    """Only immutable task IDs and public prompts may cross to the model client."""
    items = [dict(id=key, prompt=_prompt(suite, row))
             for key, row in _select(data_dir, suite, split).items()]
    digest = hashlib.sha256(json.dumps(items, sort_keys=True).encode()).hexdigest()
    frozen = json.loads(Path(__file__).with_name('frozen.json').read_text())
    if digest != frozen[suite][split]:
        raise ValueError('Selected IDs, ordering or prompts have changed')
    return items


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('data_dir', type=Path)
    parser.add_argument('suite', choices=SUITES)
    parser.add_argument('split', choices=SPLITS, default='dev', nargs='?')
    args = parser.parse_args()
    for item in load(args.data_dir, args.suite, args.split):
        print(json.dumps(item))
