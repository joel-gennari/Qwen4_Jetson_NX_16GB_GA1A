"""Prepare a private experiment bundle. Use the Round 52 manager without snapshot flags."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

from jetson.snapshot52 import prepare as launcher
from quality.variants61.cases import CASES, EXAMPLES


def jobs():
    result = []
    for i, case in enumerate(CASES):
        for assisted in (bool(i % 2), not bool(i % 2)):
            prompt = case.prompt
            if assisted:
                prefix, menu = prompt.rsplit('\nChoose the expression', 1)
                prompt = (prefix + '\nChecked caller example: ' + EXAMPLES[case.id] +
                          '\nChoose the expression' + menu)
            result.append(dict(id=case.id, example=assisted, prompt=prompt))
    return result


def prepare(out, format_check=False):
    launcher.prepare(out)
    (out/'worker.py').rename(out/'worker52.py')
    shutil.copyfile(Path(__file__).with_name('worker.py'), out/'worker.py')
    shutil.copyfile(Path(__file__).parents[1]/'response_format.py', out/'response_format.py')
    requests = jobs()
    if format_check:
        requests = [j for j in requests if not j['example'] and
                    j['id'] in ('caption', 'ledger', 'paint', 'manifest')]
    name = 'format.json' if format_check else 'jobs.json'
    (out/name).write_text(json.dumps(requests, ensure_ascii=False))
    with (out/'inputs.sha256').open('w') as sums:
        for path in sorted(out.iterdir()):
            if path.name != 'inputs.sha256':
                print(hashlib.sha256(path.read_bytes()).hexdigest(), path.name, sep='  ', file=sums)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('out', type=Path)
    parser.add_argument('--format-check', action='store_true')
    args = parser.parse_args()
    prepare(args.out, args.format_check)
