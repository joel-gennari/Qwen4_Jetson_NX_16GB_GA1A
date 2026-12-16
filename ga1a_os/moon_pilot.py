"""Moon Duel's isolated Jetson peer. Accept only arena numbers and return one move."""
import json
import sys


MOVES = 'BDJSAR'


def prompt(state):
    if (not isinstance(state, list) or len(state) != 5
            or any(type(v) is not int or not -1 <= v <= 100 for v in state)):
        raise ValueError('Invalid arena state')
    height, threat, low, high, last = state
    danger = {-1:'none', 0:'ground', 1:'knee', 2:'chest', 3:'head'}.get(threat, 'overhead')
    lane = 'low' if high and not low or height < 2 else 'high'
    previous = MOVES[last] if 0 <= last < len(MOVES) else '-'
    return ('Auto-fire duel. J jump, S slide forward, D duck, B slide back, A advance, R retreat. '
            f'Incoming: {danger}. Aim {lane}. Last: {previous}. One letter only, no markdown.')


def decide(runtime, terminal, state):
    question = prompt(state)
    info = runtime.session(runtime.STATE)
    if info['model_port'] != 8094:
        return '-'
    slot, = runtime.get(8094, 'slots', timeout=2)
    if slot['is_processing']:
        return '~'  # Still draining the last reply, or another client is active.
    # Separate direct request through the owner gateway. No chat, drafts or tools.
    body = terminal.request_body([], question, True, 'off')
    stream = terminal.request(info, '/chat/completions', body)
    try:
        for row in stream:
            if not row.startswith(b'data:'):
                continue
            if row[5:].strip() == b'[DONE]':
                break
            choices = json.loads(row[5:]).get('choices')
            if choices:
                token = (choices[0]['delta'].get('content') or '').strip(' *`\r\n').upper()
                if token:
                    return token if len(token) == 1 and token in MOVES else '-'
    finally:
        stream.close()
    return '-'


if __name__ == '__main__':
    from ga1a_os import headless, terminal
    for line in sys.stdin.buffer:
        try:
            move = decide(headless, terminal, json.loads(line))
        except Exception:
            move = '-'
        try:
            print(move, flush=True)
        except BrokenPipeError:
            break  # The player exited during inference.
