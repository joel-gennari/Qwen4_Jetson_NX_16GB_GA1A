"""Synthetic live smoke test. Run only on an idle, guarded local Jetson."""
import json
import signal

import server

TURNS = (
    ('Write the Python expression for adding 1 to x. Reply only with the expression.', 'off'),
    ('Bug: Fix an off-by-one error. I expected 5 for x=3, but got 4. '
     'What constant should I add to x instead? Reply only with the integer.', 'short'),
    ('What is 12 plus 5? Reply only with the integer.', 'off'),
)


def main():
    chat = server.Chat(None)
    for text, expected in TURNS:
        with server.local.open(server.JETSON+'slots', timeout=5) as response:
            slots = json.load(response)
        if len(slots) != 1 or slots[0]['is_processing'] is not False:
            raise RuntimeError('Expected an idle single slot')
        events = []
        signal.alarm(90)
        try:
            chat.ask(text, 'off', events.append, think='failure')
        finally:
            signal.alarm(0)
        effort = events[0]['context']['effort']
        last = events[-1]
        print(json.dumps(dict(effort=effort, budget=events[0]['context']['budget'],
                              observed=last['thought'], finish=last['done'],
                              elapsed=last['elapsed'])), flush=True)
        if (effort != expected or last['thought'] != (expected == 'short')
                or last['done'] != 'stop'):
            raise ValueError('Unexpected reasoning signal or stop')


if __name__ == '__main__':
    main()
