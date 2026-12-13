"""Collect grades only from manually reviewed private web answers."""
import argparse
import hashlib
import json
from pathlib import Path
import re

from quality.public32.cases import assess
from quality.public32.prepare import NAMES


def score(index, text):
    def grade(answer):
        row = assess(index, answer)
        row.pop('grade_s')
        return row

    row = dict(id=index, sha256=hashlib.sha256(text.encode()).hexdigest(), **grade(text))
    # Secondary diagnostic only. Leave the complete-response grade intact.
    blocks = re.findall(r'^```(?:python|py)?[ \t]*\n(.*?)^```[ \t]*$', text, re.M | re.S)
    if row['status'] == 'format' and len(blocks) == 1:
        row['code_only'] = grade(blocks[0])
    return row


def collect(folder):
    return {model: [score(i, (folder / f'{model}{i}.private').read_text()) for i in NAMES]
            for model in ('sonnet', 'opus')}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reviewed', type=Path, required=True)
    print(json.dumps(collect(parser.parse_args().reviewed), indent=2))
