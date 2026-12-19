"""Install only the GA1A workstation client, without a copy of any project."""
import argparse
from io import BytesIO
import os
from pathlib import Path
import stat
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
WIN = b'@echo off\r\npy -3 -I "%~dp0ga1a.pyz" %*\r\n'


def archive():
    data = BytesIO()
    data.write(b'#!/usr/bin/env -S python3 -I\n')
    with zipfile.ZipFile(data, 'w') as out:
        out.writestr(zipfile.ZipInfo('chat/__init__.py'), b'')
        for name in ('GA1A.command', 'ga1a_os/__init__.py', 'ga1a_os/project.py', 'ga1a_os/workspace.py',
                     'ga1a_os/creation.py', 'ga1a_os/harness.py', 'ga1a_os/ista_harness.py', 'chat/specialists.py',
                     'ga1a_os/doctor.py', 'ga1a_os/project_memory.py',
                     'ga1a_os/moon.py', 'ga1a_os/moon_audio.py', 'ga1a_os/moon_pilot.py',
                     'ga1a_os/folder_trust.py', 'ga1a_os/desktop.py', 'ga1a_os/desktop_peer.py', 'ga1a_os/ista_preview.py', 'ga1a_os/ista_session.py', 'ga1a_os/terminal.py',
                     'ga1a_os/composer.py', 'ga1a_os/typing_preview.py', 'ga1a_os/running_sum.py'):
            src = ROOT / name
            if src.is_symlink() or not src.is_file():
                raise ValueError('Missing or linked launcher source')
            out.writestr(zipfile.ZipInfo('__main__.py' if name=='GA1A.command' else name), src.read_bytes())
    return data.getvalue()


def install(folder, *, replace=False, windows=False):
    files = {'ga1a.pyz' if windows else 'ga1a': archive()}
    if windows:
        files['ga1a.cmd'] = WIN
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    if not folder.is_dir() or folder.is_symlink():
        raise ValueError('Choose a regular personal bin directory')
    for filename in files:
        path = folder / filename
        if os.path.lexists(path):
            info = path.lstat()
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise ValueError('Refusing to replace a linked or special file.')
            if not replace and path.read_bytes() != files[filename]:
                raise ValueError(f'{path} already exists. Review it before using --replace.')
    for name, data in files.items():
        with tempfile.TemporaryDirectory(dir=folder) as work:
            tmp = Path(work) / name
            tmp.write_bytes(data)
            tmp.chmod(0o700)
            os.replace(tmp, folder / name)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--replace', action='store_true', help='replace an existing desktop launcher')
    args = parser.parse_args()
    folder = Path.home() / '.local/bin'
    try:
        install(folder, replace=args.replace, windows=os.name=='nt')
    except (OSError, ValueError) as exc:
        sys.exit(str(exc))
    print(f'GA1A desktop installed in {folder}')
    if str(folder) not in os.environ.get('PATH','').split(os.pathsep):
        print('Add that directory to your user PATH and reopen the terminal.')
    print('Run ga1a in your folder. For chat without file access run ga1a chat.')
