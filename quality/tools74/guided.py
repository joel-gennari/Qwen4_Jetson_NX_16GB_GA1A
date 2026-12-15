"""Post-hoc delivery control. The same reminder is appended for both rankings."""
import json
from pathlib import Path
import re
import sys
from chat.specialists import FORMAT_REMINDER
from . import callers, live


def score(work):
    jobs = callers.jobs()
    for job in jobs:
        for turn in job['requests']:
            turn[1] += '\n' + FORMAT_REMINDER
    guard, rows, answers = live.run(work, jobs)
    for row, text in zip(rows, answers):
        expected = callers.fixture(int(row['id']))[2]
        row['passed'] = row['finish'] == 'stop' and callers.grade(text, expected)
    return dict(guard=guard, rows=rows)


def diagnose(work):
    # Keep strict scores intact. Accept a single whole fenced block for analysis.
    _, rows, answers = live.run(work, callers.jobs())
    for row, text in zip(rows, answers):
        match = re.fullmatch(r'\s*```json\s*\n(.*?)\n```\s*', text, re.S)
        value = match[1] if match else text
        print(row['id'], row['arm'], bool(match), row['finish'] == 'stop'
              and callers.grade(value, callers.fixture(int(row['id']))[2]))


if __name__ == '__main__':
    print(json.dumps(score(Path(sys.argv[1])), indent=2))
