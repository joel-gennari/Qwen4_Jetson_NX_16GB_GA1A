"""Render two private request lists. The Jetson receives no grading inputs."""
import json
from pathlib import Path
import sys

from quality.budget21.run import payload
from quality.direct25.cases import caller_expr
from quality.direct25.prepare import read
from quality.review27.client import digest
from quality.refinement30.edited import EDITED
from quality.refinement30.prompts import RAW

ARMS = ('raw', 'rewrite', 'checklist', 'edited')
TYPES = 'xs is a list of integers and k is a positive integer. The result is an integer.'
INSTRUCTIONS = {
    'rewrite': 'Rewrite this bug report as a clear, concise requirement for the developer. '
               'Return only the replacement description.',
    'checklist': 'Rewrite the requirements in this bug report as a short checklist for the developer. '
                 'Return only bullet points to accompany the original.',
}


def job(name, arm, text, limit):
    return [name, arm, dict(payload(text, 0), max_tokens=limit)]


def preparation():
    jobs = []
    for i, (name, raw) in enumerate(RAW.items()):
        for arm in list(INSTRUCTIONS)[::(-1 if i % 2 else 1)]:
            text = (f"{INSTRUCTIONS[arm]} Preserve every rule and boundary exactly. "
                    "Do not add requirements, solutions, code, algorithms or examples. "
                    f"Keep the parameter names. {TYPES}\n\nBug report:\n{raw}")
            jobs.append(job(name, arm, text, 160))
    return jobs


def prompt(name, description):
    return f"""Fix this Python bug. {TYPES}
{description}

# metric.py
def {name}(xs, k):
    return len(xs)

# compare.py
from metric import {name}
def contrast(xs, k):
    return {caller_expr(name)}

Replace only the broken return line in metric.py. Reply with one line starting with return. No fences, explanation, imports, mutation, lambda or walrus. Use Python builtins and comprehensions. Allowed methods are count, index, get, items, keys, values and intersection."""


def solving(notes):
    jobs = []
    for i, (name, raw) in enumerate(RAW.items()):
        descriptions = dict(raw=raw, edited=EDITED[name], rewrite=notes[name, 'rewrite'].strip(),
                            checklist=raw + '\n\nRequirements checklist:\n' + notes[name, 'checklist'].strip())
        for offset in (0, 1, 3, 2):
            arm = ARMS[(i + offset) % 4]
            jobs.append(job(name, arm, prompt(name, descriptions[arm]), 128))
    return jobs


def outputs(directory, jobs):
    if (directory/'exit').read_text().strip() != '0' or json.loads((directory/'requests.json').read_text()) != jobs:
        raise ValueError('Failed dispatch or changed jobs')
    for (name, arm, data), row, answer in zip(jobs, read(directory/'rows.jsonl'),
                                              read(directory/'answers.private'), strict=True):
        # The reused Round 27 client calls its second opaque request field first_budget.
        if (name, arm, digest(data['messages'][0]['content']), digest(answer)) != (
                row['name'], row.pop('first_budget'), row['prompt_sha256'], row['answer_sha256']):
            raise ValueError('Mismatched request or answer')
        yield dict(row, arm=arm), answer


def notes_from(directory):
    return {(r['name'], r['arm']): a for r, a in outputs(directory, preparation())}


if __name__ == '__main__':
    print(json.dumps(preparation() if len(sys.argv) == 1 else solving(notes_from(Path(sys.argv[1])))))
