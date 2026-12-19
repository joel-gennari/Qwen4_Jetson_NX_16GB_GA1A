#!/usr/bin/env -S python3 -I
"""Workstation launcher for local projects and remote interactive chat."""
import base64
from datetime import datetime
import os
from pathlib import Path
import secrets
import subprocess
import sys
import unicodedata

SSH = ['ssh', '-o', 'StrictHostKeyChecking=yes']
# Allow a separately staged terminal while an earlier gateway stays in service.
# Prefer the normal installation as soon as it supports desktop transfers.
COMMAND = ('if [ -d "$HOME/.local/share/ga1a-terminal/current" ] && '
           '! grep -q -- --desktop-help "$HOME/.local/share/ga1a-os/current/ga1a_os/terminal.py"; then '
           'cd "$HOME/.local/share/ga1a-terminal/current" || exit 1; '
           'set -- /usr/bin/python3 -EsB -m ga1a_os.terminal; '
           'else set -- "$HOME/.local/bin/ga1a"; fi; exec "$@"')
LIMIT = 2 * 1024 * 1024


def desktop():
    if sys.platform != 'win32':
        return Path.home() / 'Desktop'

    # The Windows Desktop can be redirected, including to OneDrive.
    import ctypes
    import uuid
    folder = uuid.UUID('B4BFCC3A-DB2C-424C-B029-7FE99A87C641').bytes_le
    guid = (ctypes.c_ubyte * 16).from_buffer_copy(folder)
    path = ctypes.c_wchar_p()
    try:
        result = ctypes.windll.shell32.SHGetKnownFolderPath(
            ctypes.byref(guid), 0, None, ctypes.byref(path))
        if result or not path.value:
            raise OSError('Desktop unavailable')
        return Path(path.value)
    finally:
        if path:
            ctypes.windll.ole32.CoTaskMemFree(path)


def save(payload):
    data = base64.b64decode(payload, validate=True)
    if not data or len(data) > LIMIT or b'\x00' in data:
        raise ValueError('Invalid page')
    data.decode('utf-8')
    folder = desktop()
    stem = datetime.now().strftime('GA1A Page %Y-%m-%d %H.%M.%S')
    for i in range(100):
        name = stem + (f' ({i + 1})' if i else '') + '.html'
        path = folder / name
        try:
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, 'O_BINARY', 0), 0o600)
        except FileExistsError:
            continue
        try:
            with os.fdopen(fd, 'wb') as output:
                output.write(data)
        except BaseException:
            path.unlink(missing_ok=True)
            raise
        return path
    raise FileExistsError('Too many copies')


def relay(source, output, tag):
    # Model text and keyboard echoes are stripped of the record separator.
    # Stream ordinary terminal output immediately, even without a newline.
    prefix = b'\x1eGA1A-' + tag.encode('ascii') + b' '
    frame = None
    failure = b'  Save failed. Check Desktop permissions and try /save again.\r\n'
    while True:
        chunk = source.read1(32768)
        if not chunk:
            if frame is not None:
                output.write(b'  Transfer interrupted. No file saved.\r\n')
            output.flush()
            return
        while chunk:
            if frame is None:
                text, marker, chunk = chunk.partition(b'\x1e')
                output.write(text)
                if marker:
                    frame = bytearray(marker)
            else:
                part, end, chunk = chunk.partition(b'\n')
                frame.extend(part)
                if len(frame) > 3 * 1024 * 1024:
                    raise ValueError('Oversized transfer')
                if end:
                    try:
                        if not frame.startswith(prefix):
                            raise ValueError('Unknown transfer')
                        path = save(bytes(frame[len(prefix):]).rstrip(b'\r'))
                        location = ''.join(c for c in str(path) if unicodedata.category(c)[0] != 'C')
                        output.write(f'  Saved to {location}\r\n'.encode('utf-8'))
                    except (OSError, ValueError):
                        output.write(failure)
                    frame = None
        output.flush()


def main(args):
    if args in (['doctor'], ['ready']):
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from ga1a_os import doctor
        return doctor.ready() if args == ['ready'] else doctor.run()
    original = '--qwen4' in args
    if original:
        args = [arg for arg in args if arg != '--qwen4']
        if args not in ([], ['.'], ['project'], ['chat']):
            raise SystemExit('Use ga1a [chat|project|.] --qwen4')
    if args in ([], ['.'], ['project'], ['chat']):
        if not sys.stdin.isatty() or not sys.stdout.isatty():
            raise SystemExit('Open GA1A in an interactive terminal.')
        base = Path(__file__).resolve().parent
        if base.is_file() or (base / 'ga1a_os/desktop.py').is_file():
            sys.path.insert(0, str(base))
            from ga1a_os import desktop as workstation
            return workstation.main(save, chat_only=args == ['chat'], original=original)
        # Older standalone copies have no local project modules.
        if args in (['.'], ['project']):
            raise SystemExit('Install the workstation launcher to enable folder access.')
        print('  Chat only  ·  No project access. Install the workstation launcher for files.', flush=True)
        args = []
    if args in (['--help'], ['help']):
        print('  ga1a         ISTA 32K Quick · chat or work on files')
        print('  ga1a --qwen4 Use the original Qwen4 gateway for this session')
        print('  ga1a .       Review access to the current folder')
        print('  /files       List eligible files locally    /project   Ask about this folder')
        print('  ga1a chat    Open quick chat without project access', flush=True)
        print('  /untrust     Forget this folder and switch to chat only', flush=True)
        print('  ga1a doctor  Check your connection and Jetson health')
        print('  ga1a ready   Quickly check resident ISTA 32K availability')
        print('  /model       Choose Qwen4 for faster replies or ISTA for coding repairs')
        print('  /play        Moon Duel against the active model    Esc    Return to chat')
        print('  /undo        Review the last project save')
        print('  /remember    Save a local note    /resume    Review it    /forget    Delete it', flush=True)
    if args:
        if len(args) != 1 or args[0] not in ('ask', 'help', '--help', 'about'):
            raise SystemExit('Use ga1a [.|project|chat|doctor|ask|help|about]')
        if args == ['ask'] and sys.stdin.isatty():
            raise SystemExit('Pipe one question into ga1a ask.')
        option = '--desktop-help' if args[0] in ('help', '--help') else args[0]
        command = COMMAND
        if option == 'ask':
            command = ('addon="$HOME/.local/share/ga1a-ista/current/ga1a_os/ista_resident.py"; '
                       'if [ -f "$addon" ]; then exec /usr/bin/python3 -IB "$addon" ask; fi; ' + COMMAND)
        return subprocess.call([*SSH, '-T', 'jetson', command, option])
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        raise SystemExit('Open GA1A in an interactive terminal.')
    tag = secrets.token_hex(16)
    # Leave keyboard input, resizing and raw terminal mode to OpenSSH.
    with subprocess.Popen([*SSH, '-t', 'jetson', COMMAND, '--desktop', tag],
                          stdout=subprocess.PIPE) as session:
        try:
            relay(session.stdout, sys.stdout.buffer, tag)
            return session.wait()
        finally:
            if session.poll() is None:
                session.terminate()


if __name__ == '__main__':
    try:
        sys.exit(main(sys.argv[1:]))
    except (EOFError, KeyboardInterrupt):
        print()
    except (OSError, ValueError) as exc:
        sys.exit('GA1A could not start. '+ascii(str(exc)))
