"""Chat with Magnitude on this computer using the GA1A terminal."""
import argparse
from contextlib import closing
from http.client import HTTPConnection, HTTPException
import json
import os
import sys

from ga1a_os import terminal, updates

BASE = '/inference/v1'
LIMIT = 1024 * 1024
HELP = terminal.HELP
ERRORS = (OSError, HTTPException, ValueError, KeyError, TypeError, AttributeError, RecursionError)


def request(info, path, body=None):
    """Connect directly. Never follow redirects or use proxy settings."""
    headers = {'Content-Type': 'application/json'}
    key = os.getenv('GA1A_LOCAL_API_KEY')
    if key:
        if not key.isascii() or not key.isprintable():
            raise terminal.Unavailable('Check GA1A_LOCAL_API_KEY.')
        headers['Authorization'] = 'Bearer ' + key
    payload = None if body is None else json.dumps(dict(body, model=info.model))
    with closing(HTTPConnection('127.0.0.1', info.port, timeout=5 if body is None else 480)) as client:
        client.request('GET' if body is None else 'POST', info.base + path, payload, headers)
        with client.getresponse() as response:
            if response.status in (401, 403):
                raise terminal.Unavailable('Access denied. Check the server and GA1A_LOCAL_API_KEY.')
            if response.status == 413:
                raise terminal.Unavailable('Request too large. Try /new or a shorter prompt.')
            if response.status != 200:
                raise terminal.Unavailable(f'Local server returned HTTP {response.status}. Check the model and port.')
            if body is None:
                data = response.read(LIMIT + 1)
                if len(data) > LIMIT:
                    raise terminal.Unavailable('Model list too large.')
                yield data
                return
            while line := response.readline(LIMIT + 1):
                if len(line) > LIMIT:
                    raise terminal.Unavailable('Chat event too large.')
                yield line


def model_id(value):
    if not isinstance(value, str) or not value.strip() or not value.isprintable() or len(value) > 512:
        raise terminal.Unavailable('Expected a printable model ID.')
    return value


def models(info):
    rows = json.loads(b''.join(request(info, '/models')))['data']
    if not isinstance(rows, list):
        raise terminal.Unavailable('Unexpected model list.')
    if not rows:
        raise terminal.Unavailable('Download a model in Magnitude, then try again.')
    return [model_id(row['id']) for row in rows]


def choose(ids):
    if len(ids) == 1:
        return ids[0]
    for number, name in enumerate(ids, 1):
        print(f'  {number}. {name}')
    while True:
        choice = input('  Model number > ').strip()
        if choice == '/exit':
            raise EOFError
        if choice.isdecimal() and len(choice) <= 8 and 1 <= int(choice) <= len(ids):
            return ids[int(choice)-1]
        print('  Enter a listed number or /exit.')


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if args and args[0] in ('update', 'rollback', 'changelog'):
        raise SystemExit(updates.command_line(args))
    parser = argparse.ArgumentParser(description=__doc__, epilog=updates.HELP)
    parser.add_argument('--port', type=int, default=10100, help='Loopback port (default 10100)')
    parser.add_argument('--base', choices=(BASE, '/v1'), default=BASE, help='API path (default /inference/v1)')
    parser.add_argument('--model', help='Exact model ID to skip discovery')
    info = parser.parse_args(argv)
    if not 1 <= info.port <= 65535:
        parser.error('Choose a port between 1 and 65535.')
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        raise SystemExit('Open GA1A in an interactive terminal.')
    try:
        import readline
        readline.set_auto_history(False)
    except ImportError:
        pass
    terminal.welcome('Local chat   /   Magnitude' if info.base == BASE else 'Local chat   /   OpenAI-compatible API')
    notices = updates.Notices()
    print('  Chat only. Jetson services and live preview are unavailable.')
    try:
        info.model = choose(models(info)) if info.model is None else model_id(info.model)
    except (EOFError, KeyboardInterrupt):
        print()
        return
    except terminal.Unavailable as exc:
        raise SystemExit(str(exc)) from None
    except ERRORS:
        raise SystemExit('Open Magnitude or run magnitude serve. Check --port and --base.') from None
    print(terminal.blue('  Model', 81) + f'   {info.model}   /   127.0.0.1:{info.port}{info.base}')
    print('  ' + HELP)
    history = []
    while True:
        notices.show()
        try:
            command = input('\n' + terminal.blue('  You', 117) + ' > ').strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return
        try:
            if command == '/exit':
                return
            if command == '/new':
                history.clear()
                print('  Started a new conversation.')
            elif command == '/status':
                print('  Model listed.' if info.model in models(info) else '  Model unavailable.')
            elif command in ('/help', '/about'):
                terminal.guide(command, local=True)
            elif command.startswith('/'):
                if not notices.handle(command):
                    print('  ' + HELP)
            elif command:
                terminal.answer(info, history, command, transport=request)
        except KeyboardInterrupt:
            print('\n  Interrupted. No automatic retry.')
        except terminal.Unavailable as exc:
            print('\n  ' + str(exc))
        except ERRORS:
            print('\n  Local request failed. Check the server and try /status.')


if __name__ == '__main__':
    main()
