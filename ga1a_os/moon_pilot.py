"""Moon Duel's isolated Jetson peer. Accept only arena numbers and return one move."""
import json
import sys


MOVES = 'BJSAR'
STRICT_MOVE = ' Return only the capital letter of one available move.'


def prompt(state):
    if (not isinstance(state, list) or len(state) != 5
            or any(type(v) is not int or not -1 <= v <= 150 for v in state)):
        raise ValueError('Invalid arena state')
    player, threat, edge, due, impact = state
    slides = 'B slide back' if edge == 1 else 'S slide forward' if edge == -1 else 'S slide forward, B slide back'
    if threat == 0 and 0 <= impact < 45:
        goal = 'Jump over incoming ground shot.'
    elif threat == 2 and 0 <= impact < 32:
        goal = 'Slide under incoming chest shot.'
    elif player == 2 and due < 28:
        goal = 'Slide to fire low past standing rival.'
    elif player == 0 and due < 28:
        goal = 'Match low shot with slide to cancel it.'
    else:
        goal = 'Walk to reposition. Choose A or R.'
    return (f'Arcade duel. {slides}, A advance, R retreat, J jump only over ground shots. '
            f'{goal} One letter only, no markdown.')


def decide(runtime, terminal, state, *, retry=False):
    question = prompt(state)
    if retry:
        question += STRICT_MOVE
    info = runtime.session(runtime.STATE)
    if info['model_port'] != 8094:
        return '!'
    slot, = runtime.get(8094, 'slots', timeout=2)
    if slot['is_processing']:
        return '~'  # Still draining the last reply, or another client is active.
    # Separate direct request through the owner gateway. No chat, drafts or tools.
    body = terminal.request_body([], question, True, 'off')
    return first_move(terminal.request(info, '/chat/completions', body))


def ista_decide(model, state):
    """Use the active private slot. The move never becomes a chat turn."""
    question = prompt(state) + STRICT_MOVE
    with model.http('/slots') as response:
        slot, = json.load(response)
    if slot['is_processing']:
        return '~'
    body = model.terminal.request_body([], question, True, 'off')
    return first_move(model.transport(None, '/chat/completions', body, scope=None))


def first_move(stream):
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


def response(runtime, terminal, line, retry):
    try:
        return decide(runtime, terminal, json.loads(line), retry=retry)
    except terminal.Unavailable as exc:
        # The signed gateway can reject a race after the slot preflight.
        return '~' if str(exc).startswith('Model busy.') else '!'
    except Exception:
        return '!'  # Never send exception text over the game protocol.


if __name__ == '__main__':
    from ga1a_os import headless, terminal
    retry = False
    for line in sys.stdin.buffer:
        move = response(headless, terminal, line, retry)
        if move != '~':
            retry = move == '-'
        try:
            print(move, flush=True)
        except BrokenPipeError:
            break  # The player exited during inference.
