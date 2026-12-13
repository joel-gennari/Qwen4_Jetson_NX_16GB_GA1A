"""Validate private text and export telemetry. Run on Mac with the driver directory on PYTHONPATH."""
from pathlib import Path
import io
import json
import sys

from client import TASKS, choice, clarification, early, payload
from transport import digest
from quality.clarify31.report import guard


def collect(work):
    rows = [json.loads(line) for line in (work/'rows.jsonl').read_text().splitlines()]
    answers = [json.loads(line) for line in (work/'answers.private').read_text().splitlines()]
    stream = iter(zip(rows, answers, strict=True))

    def read(stage, prompt, name):
        row, text = next(stream)
        if (row['name'] != name or row['stage'] != stage or digest(prompt) != row['prompt_sha256']
                or digest(text) != row['answer_sha256']):
            raise ValueError('Mismatched prompt, answer or stage')
        return row, text

    for name, original, labels, values in TASKS:
        def replay(endpoint, body):
            row, answer = read('check', body['messages'][0]['content'], name)
            plan_row.append(row)
            delta = dict(content=answer, reasoning=row['thought'])
            event = dict(choices=[dict(delta=delta, finish_reason=row['finish'])])
            return io.BytesIO(b'data: ' + json.dumps(event).encode() + b'\n')

        plan_row = []
        plan = early.inspect(payload(original, False)['messages'], replay)
        plan_row[0].update(asked=bool(plan['ask']), proposed=bool(plan.get('assumption')))
        if not labels:
            continue
        rule = plan['assumption']
        i = choice(rule, labels, values)
        if i is None or not plan['ask']:
            raise ValueError('Missing or unclear proposal')
        for stage, detail, index in [('proposal', rule, i), ('override', 'Use ' + labels[1-i] + '.', 1-i)]:
            row, answer = read(stage, clarification.confirmed(original, detail), name)
            row['expected'] = values[index]
            row['correct'] = answer.strip() == values[index] and row['finish'] == 'stop'
    if next(stream, None) is not None:
        raise ValueError('Unexpected request')
    return dict(health=guard(work), rows=rows)


if __name__ == '__main__':
    print(json.dumps(collect(Path(sys.argv[1])), indent=2))
