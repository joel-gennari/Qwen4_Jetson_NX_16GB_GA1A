#!/usr/bin/python3 -IB
"""Optional Jetson console. Use the installed gateway only after OS login."""
from contextlib import closing
from http.client import HTTPConnection, HTTPException
import json
import os
from pathlib import Path
import shutil
import sys
import unicodedata


MARK = (
    ' ▄████▄   ▄████▄   ▄██   ▄████▄      ▄████▄   ▄█████',
    ' ██       ██  ██    ██   ██  ██      ██  ██   ██    ',
    ' ██ ▄██   ██████    ██   ██████      ██  ██   ▀████▄',
    ' ██  ██   ██  ██    ██   ██  ██      ██  ██       ██',
    ' ▀████▀   ██  ██   ████  ██  ██      ▀████▀   █████▀',
)
HELP = '/status    /new    /live fast|checked|off    /think off|short|full    /exit'
THINKING = ('off', 'short', 'full')
BASE = '/ga1a/v1'


def blue(text, shade=75):
    if not sys.stdout.isatty() or 'NO_COLOR' in os.environ or os.getenv('TERM') == 'dumb':
        return text
    return f'\033[38;5;{shade}m{text}\033[0m'


def welcome(subtitle='Jetson Orin NX   /   Qwen4'):
    print()
    if shutil.get_terminal_size().columns >= 58 and sys.stdout.encoding.lower() == 'utf-8':
        for row, shade in zip(MARK, (117, 81, 75, 69, 63)):
            print('  ' + blue(row, shade))
        print()
    print(blue('  GA1A OS') + '   /   ' + subtitle)


def visible(part):
    # Do not let model output change terminal state, title or clipboard.
    return ''.join(c for c in part if c in '\n\t' or unicodedata.category(c) not in ('Cc', 'Cf', 'Cs'))


class Unavailable(Exception):
    pass


def request(info, path, body=None):
    if info['model_port'] != 8094:
        raise Unavailable('The reference model is offline.')
    with closing(HTTPConnection('127.0.0.1', info['editor_port'],
                                timeout=480 if body else 4)) as client:
        headers = {'Authorization': 'Bearer ' + info['api_key'], 'Content-Type': 'application/json'}
        client.request('POST' if body else 'GET', BASE + path,
                       json.dumps(body) if body else None, headers)
        with client.getresponse() as response:
            if response.status == 413:
                raise Unavailable('Context full. Use /new to start another chat.')
            if response.status == 409:
                raise Unavailable('Model busy. Try again when it is idle.')
            if response.status != 200:
                raise Unavailable('Gateway unavailable. Check /status.')
            yield from response


def status(runtime, thinking='off'):
    info = runtime.session(runtime.STATE)
    models = json.loads(b''.join(request(info, '/models')))
    if not any(m['id'] == 'qwen4-off' for m in models['data']):
        raise Unavailable('Qwen4 is unavailable.')
    props = runtime.get(info['model_port'], 'props')
    size = int(props['default_generation_settings']['n_ctx'])
    state = 'Sleeping (wakes on Send)' if props.get('is_sleeping') else 'Ready'
    print(blue('  ' + state, 81) + f'   /   {size:,} context   /   Thinking {thinking}')


def request_body(history, prompt, direct, thinking):
    if thinking not in THINKING:
        raise ValueError('Invalid thinking mode')
    body = dict(model='qwen4-off', stream=True, messages=[*history, dict(role='user', content=prompt)])
    if direct:
        body['ga1a_direct'] = True
    if thinking != 'off':
        body.update(model='qwen4', ga1a_thinking=thinking)
    return body


def answer(info, history, prompt, *, transport=None, ticket=None, direct=False, thinking='off'):
    body = request_body(history, prompt, direct, thinking)
    turn = body['messages'][-1]
    if ticket:
        body['ga1a_preview'] = ticket
    parts, reason = [], None
    label = '  GA1A  ' if thinking == 'off' else f'  GA1A · {thinking.title()}  '
    print(blue(label), end='', flush=True)
    for line in (transport or request)(info, '/chat/completions', body):
        if not line.startswith(b'data:'):
            continue
        data = line[5:].strip()
        if data == b'[DONE]':
            if reason == 'stop' and ''.join(parts).strip():
                history.extend([turn, dict(role='assistant', content=''.join(parts))])
                print()
                return
            break
        event = json.loads(data)
        if 'error' in event:
            break
        if event.get('choices') == []:
            continue
        choice, = event['choices']
        fragment = choice['delta'].get('content')
        if fragment is not None and not isinstance(fragment, str):
            raise Unavailable('Expected a text reply.')
        chunk = visible(fragment or '')
        if chunk:
            parts.append(chunk)
            print(chunk, end='', flush=True)
        reason = choice.get('finish_reason') or reason
    raise Unavailable('Incomplete reply. This turn was left out of the conversation.')


def main(runtime):
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        raise SystemExit('Open GA1A in an interactive terminal.')
    try:
        import readline
        readline.set_auto_history(False)
    except ImportError:
        pass
    welcome()
    from ga1a_os import composer, typing_preview, updates
    notices = updates.Notices()
    capable = (os.environ.get('TERM', 'dumb') != 'dumb'
               and sys.stdout.encoding.lower() == 'utf-8')
    live = capable and (Path.home()/'.config/ga1a/live-typing').is_file()
    direct = live
    thinking, pending_mode = 'off', None
    history = []
    command = '/status'
    preview = None
    while True:
        try:
            if command == '/status':
                status(runtime, thinking)
            elif command == '/new':
                history.clear()
                pending_mode = None
                print('  Started a new conversation.')
            elif command == '/exit':
                return
            elif command in ('/live on', '/live fast', '/live checked', '/live off'):
                live = capable and command != '/live off'
                direct = live and command != '/live checked'
                if not live:
                    print('  Live preview off.')
            elif command == '/think' or command.startswith('/think '):
                value = command[6:].strip().lower()
                if not value:
                    value = 'short' if thinking == 'off' else 'off'
                if value == 'on':
                    value = 'short'
                if value in THINKING:
                    thinking = value
                    print(blue(f'  Thinking {thinking} · chat default'))
                    if pending_mode is not None:
                        print('  This decision keeps its original setting.')
                else:
                    print('  Use /think off, /think short or /think full.')
            elif command.startswith('/'):
                if not notices.handle(command):
                    print('  ' + HELP)
            elif command:
                local = preview.local_answer(command) if preview else None
                if local is not None:
                    print(blue('  GA1A  ') + local)
                    history.extend([dict(role='user', content=command),
                                    dict(role='assistant', content=local)])
                else:
                    ticket = preview.submit(command) if preview else None
                    # The gateway binds a clarification to its original model settings.
                    mode = pending_mode or (preview.thinking if preview else thinking)
                    answer(runtime.session(runtime.STATE), history, command, ticket=ticket, direct=direct,
                           thinking=mode)
                    pending_mode = mode if history[-1]['content'].startswith('GA1A decision ') else None
        except Unavailable as exc:
            print('\n  ' + str(exc))
        except KeyboardInterrupt:
            print('\n  Interrupted. No automatic retry.')
        except (OSError, HTTPException, ValueError, KeyError, TypeError):
            print('\n  Cannot reach GA1A. Check the service and try /status.')
        finally:
            if preview:
                preview.close()
                preview = None
        notices.show()
        if command == '/status':
            print('\n  ' + HELP)
        if live and command in ('/status', '/live on', '/live fast', '/live checked'):
            mode = 'Fast · Direct replies' if direct else 'Checked · Task check first'
            print(blue('  ' + mode + ' · Drafts on this Jetson · /live off to disable'))
        try:
            if live:
                preview = typing_preview.Preview(runtime, history, direct=direct,
                                                 thinking=pending_mode or thinking)
                command = composer.read_prompt(preview).strip()
            else:
                print('\n' + blue('  You', 117), end='', flush=True)
                command = input(' > ').strip()
        except (EOFError, KeyboardInterrupt):
            if preview:
                preview.close()
            print()
            return


if __name__ == '__main__':
    sys.path.insert(0, str(Path.home()/'.local/share/ga1a-os/current'))
    if len(sys.argv) > 1:
        from ga1a_os import updates
        raise SystemExit(updates.command_line(sys.argv[1:], installed=True))
    from ga1a_os import headless
    main(headless)
