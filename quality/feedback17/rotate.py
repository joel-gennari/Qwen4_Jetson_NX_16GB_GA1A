"""Check sensitivity to option labels. No changes to programs or grading."""
import json
from pathlib import Path
import signal

from quality.feedback17.run import EXAMPLES, TASKS, attempt, deadline, probe
from quality.repairs.tasks import SLOT, prompt


def convert(code, shift):
    return ''.join('ABC'[('ABC'.index(c) + shift) % 3] for c in code)


def rotated(name, shift):
    def menu(match):
        choices = match[1].split('§')
        return '[' + ' / '.join(f'{letter}: {choices[(i + shift) % 3]}'
                               for i, letter in enumerate('ABC')) + ']'
    source = SLOT.sub(menu, TASKS[name])
    # Reordering whole fragments does not change the rendered source length.
    suffix = prompt(name)[len(source):]
    call, value = EXAMPLES[name]
    return f"One regression test requires {call} to return {json.dumps(value)}.\n" + source + suffix


def main():
    options = json.loads(Path(__file__).with_name('allowed.json').read_text())
    log = Path(Path('logs/latest').read_text().strip())
    probe()
    signal.signal(signal.SIGALRM, deadline)
    for i, name in enumerate(TASKS):
        for shift in ((2, 1) if i % 2 else (1, 2)):
            allowed = sorted(convert(code, -shift) for code in options[name])
            signal.alarm(90)
            try:
                step = attempt(rotated(name, shift), allowed, log)
            finally:
                signal.alarm(0)
            print(json.dumps(dict(task=name, shift=shift, step=step)), flush=True)


if __name__ == '__main__':
    main()
