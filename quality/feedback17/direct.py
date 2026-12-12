"""Give the new public check up front and issue just one constrained call."""
import json
from pathlib import Path
import signal

from quality.feedback17.run import EXAMPLES, TASKS, attempt, deadline, probe, prompt


def direct(name, options, log):
    call, value = EXAMPLES[name]
    text = f"One regression test requires {call} to return {json.dumps(value)}.\n" + prompt(name)
    return attempt(text, options, log)


def main():
    options = json.loads(Path(__file__).with_name('allowed.json').read_text())
    log = Path(Path('logs/latest').read_text().strip())
    probe()
    signal.signal(signal.SIGALRM, deadline)
    for name in TASKS:
        signal.alarm(90)
        try:
            step = direct(name, options[name], log)
        finally:
            signal.alarm(0)
        print(json.dumps(dict(task=name, steps=[step])), flush=True)


if __name__ == '__main__':
    main()
