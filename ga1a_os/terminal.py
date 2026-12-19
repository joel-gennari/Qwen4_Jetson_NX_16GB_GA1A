#!/usr/bin/python3 -IB
"""Optional Jetson console. Use the installed gateway only after OS login."""
import base64
from contextlib import closing
from http.client import HTTPConnection, HTTPException
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
import textwrap
import unicodedata


MARK = (
    ' ▄████▄   ▄████▄   ▄██   ▄████▄      ▄████▄   ▄█████',
    ' ██       ██  ██    ██   ██  ██      ██  ██   ██    ',
    ' ██ ▄██   ██████    ██   ██████      ██  ██   ▀████▄',
    ' ██  ██   ██  ██    ██   ██  ██      ██  ██       ██',
    ' ▀████▀   ██  ██   ████  ██  ██      ▀████▀   █████▀',
)
HELP = '/help   Controls    /about   Capabilities    /status    /new    /exit'
IDEA_KEYS = 'Ctrl-G (Fn+Ctrl-G on Mac)'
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


def guide(command, *, local=False, desktop=False):
    """Offline help. Never turn a navigation command into a model request."""
    from ga1a_os import updates
    width = max(22, min(shutil.get_terminal_size().columns - 4, 74))

    def section(title, *lines):
        print(blue('\n  ' + title, 81))
        for line in lines:
            print(textwrap.fill(line, width=width, initial_indent='  ', subsequent_indent='    ',
                                replace_whitespace=False, break_on_hyphens=False))

    if command == '/about':
        try:
            version = ' ' + updates.current()
        except updates.ERRORS:
            version = ''
        if local:
            section('GA1A' + version + '  /  Local chat',
                    'Chat with the model running on this computer. Only submitted turns go to the provider.',
                    'The Jetson terminal adds live previews and an API for headless clients.')
        else:
            section('GA1A OS' + version + '  /  Headless Jetson',
                    'Your Jetson runs Qwen4. Chat over SSH or connect an editor to the headless API.')
            section('Try a live edit',
                    'Use /live fast. Type “Draw a boy holding a light” and pause. Add “ blue balloon”.',
                    'GA1A clears the old reply and can reuse the unchanged prompt. Enter continues a matching draft.')
            section('Reusing code  /  Optional API client',
                    'A client with its own checks can keep verified sections of an interrupted file.',
                    'In one JavaScript test, keeping 200 of 220 lines cut revision time from 44.63 s to 5.51 s.',
                    'Chat and Cline do not splice old code automatically. See chat/STREAM_SECTIONS.md in the repo.')
        section('Explore', '/help for commands and shortcuts')
        return
    section('Chat', '/new   Clear this chat     /status   Check model     /exit   Quit',
            '/about   What GA1A can do')
    if not local:
        if not desktop:
            section('Moon Duel', '/play   Face Qwen4 in the arena. Esc returns to chat.')
        section('Live replies',
                '/live fast      Start answering during pauses',
                '/live checked   Check the task first',
                '/live off       Send only on Enter',
                'Live modes send unsent drafts to the Jetson. Use a UTF-8 terminal.',
                IDEA_KEYS + '   Load an idea. Press again to cycle.',
                'Ctrl-T   Cycle thinking for one draft     Esc   Cancel preview',
                'PgUp/PgDn   Scroll reply     Ctrl-U   Clear before cursor')
        section('HTML pages', '/save   Save the last HTML page to your Desktop.' if desktop else
                '/save   Save the last HTML page on the Jetson and show how to copy it.')
        section('Thinking', '/think off   Fast     /think short   512 tokens     /think full   1,536',
                'These settings last for the session. Thinking can delay the first word.')
        section('One question from the shell', "printf '%s\\n' 'What is a mutex?' | ga1a ask")
    section('Updates', '/update   Check GitHub     /update on|off   Daily checks',
            '/changelog   Find release notes on GitHub')


def visible(part):
    # Do not let model output change terminal state, title or clipboard.
    return ''.join(c for c in part if c in '\n\t' or unicodedata.category(c) not in ('Cc', 'Cf', 'Cs'))


class Unavailable(Exception):
    pass


def request(info, path, body=None):
    if info['model_port'] != 8094 and not (info['model_port'] == 18094 and info.get('profile') in ('ista32', 'ista64')):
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


def answer(info, history, prompt, *, transport=None, ticket=None, direct=False, thinking='off', plain=False):
    body = request_body(history, prompt, direct, thinking)
    turn = body['messages'][-1]
    if ticket:
        body['ga1a_preview'] = ticket
    parts, reason = [], None
    label = '  GA1A  ' if thinking == 'off' else f'  GA1A · {thinking.title()}  '
    if not plain:
        print(blue(label), end='', flush=True)
    for line in (transport or request)(info, '/chat/completions', body):
        if not line.startswith(b'data:'):
            continue
        data = line[5:].strip()
        if data == b'[DONE]':
            if reason == 'stop' and ''.join(parts).strip():
                history.extend([turn, dict(role='assistant', content=''.join(parts))])
                if plain:
                    reply = ''.join(parts)
                    print(reply, end='' if reply.endswith('\n') else '\n')
                else:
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
            if not plain:
                print(chunk, end='', flush=True)
        reason = choice.get('finish_reason') or reason
    raise Unavailable('Incomplete reply. This turn was left out of the conversation.')


def html_page(reply):
    """Accept a single whole page, plain or in a standalone Markdown block."""
    text = reply.strip()
    if re.search(r'(?m)^ *```', text):
        blocks = re.split(r'(?m)^ *```', text)
        if len(blocks) != 3 or blocks[2].split('\n', 1)[0].strip():
            return None
        language, _, text = blocks[1].partition('\n')
        if language.strip().lower() not in ('', 'html', 'htm'):
            return None
        text = text.strip()
    if (re.fullmatch(r'(?:<!doctype\s+html\s*>\s*)?<html\b[^>]*>.*</html\s*>', text, re.I | re.S)
            and len(re.findall(r'</?html\b', text, re.I)) == 2):
        return text + '\n'
    return None


def save_page(page, desktop=None):
    if not page:
        print('  Ask for one complete HTML page, then use /save.')
        return
    if desktop:
        data = page.encode('utf-8')
        if len(data) > 2 * 1024 * 1024:
            print('  Cannot save a page larger than 2 MiB.')
            return
        # The launcher chooses the filename and reports success after closing it.
        print('\x1eGA1A-' + desktop + ' ' + base64.b64encode(data).decode('ascii'), flush=True)
        return
    directory = Path.home() / '.local/state/ga1a-pages'
    try:
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        info = directory.stat()
        if (directory.resolve() != directory or info.st_uid != os.getuid()
                or info.st_mode & 0o077 or any((p / '.git').exists() for p in (directory, *directory.parents))):
            raise OSError
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=directory,
                                         prefix='ga1a-', suffix='.html', delete=False) as output:
            output.write(page)
    except OSError:
        print('  Cannot save. Check the private folder ~/.local/state/ga1a-pages.')
        return
    name = Path(output.name).name
    print(blue('  Saved on Jetson   ~/.local/state/ga1a-pages/' + name))
    print('  Copy from a new Mac Terminal tab, then review before opening.')
    print(f'  scp jetson:.local/state/ga1a-pages/{name} ~/Downloads/')


def ask(runtime, *, max_kib=64):
    """One submitted question. No draft, history, update check or client tools."""
    if sys.stdin.isatty():
        raise SystemExit('Pipe one question into ga1a ask.')
    try:
        data = sys.stdin.buffer.read(max_kib * 1024 + 1)
        if len(data) > max_kib * 1024:
            raise SystemExit(f'Input exceeds {max_kib} KiB.')
        prompt = data.decode('utf-8').strip()
        if not prompt or prompt.startswith(('/', '<task>')) or '\x00' in prompt:
            raise SystemExit('Expected a plain text question.')
        answer(runtime.session(runtime.STATE), [], prompt, direct=True, plain=True)
    except UnicodeDecodeError:
        raise SystemExit('Expected UTF-8 text.') from None
    except Unavailable as exc:
        raise SystemExit(str(exc)) from None
    except (OSError, HTTPException, ValueError, KeyError, TypeError):
        raise SystemExit('GA1A request failed. Check the headless service.') from None


def main(runtime, *, desktop=None):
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
    page = None
    command = '/status'
    preview = None
    while True:
        try:
            if command == '/status':
                status(runtime, thinking)
            elif command == '/new':
                history.clear()
                page = None
                pending_mode = None
                print('  Started a new conversation.')
            elif command == '/save':
                save_page(page, desktop)
            elif command == '/exit':
                return
            elif command == '/play':
                if pending_mode is not None:
                    print('  Answer the pending clarification before starting Moon Duel.')
                else:
                    from ga1a_os import moon
                    moon.play(local=True)
            elif command in ('/help', '/about'):
                guide(command, desktop=bool(desktop))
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
                page = None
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
                    if pending_mode is None:
                        page = html_page(history[-1]['content'])
                        if page:
                            print(blue('  Type /save to save this page to your Desktop.' if desktop else
                                       '  /save   Save this page and get the Mac copy command'))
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
            print(blue('\n  ' + HELP, 117))
            if not live and capable:
                print('  Try /live fast to preview replies as you type.')
        if live and command in ('/status', '/live on', '/live fast', '/live checked'):
            mode = 'Fast · Direct replies' if direct else 'Checked · Task check first'
            print(blue('  ' + mode + ' · Drafts on this Jetson · /live off to disable'))
            print('  Pause to preview. Edit to revise. Enter continues a matching reply.')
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
    if sys.argv[1:] in (['--help'], ['help'], ['about'], ['--desktop-help']):
        guide('/about' if sys.argv[1] == 'about' else '/help', desktop=sys.argv[1] == '--desktop-help')
    elif len(sys.argv) == 3 and sys.argv[1] == '--desktop' and re.fullmatch('[0-9a-f]{32}', sys.argv[2]):
        from ga1a_os import headless
        main(headless, desktop=sys.argv[2])
    elif sys.argv[1:] == ['ask']:
        from ga1a_os import headless
        ask(headless)
    elif len(sys.argv) > 1:
        from ga1a_os import updates
        raise SystemExit(updates.command_line(sys.argv[1:], installed=True))
    else:
        from ga1a_os import headless
        main(headless)
